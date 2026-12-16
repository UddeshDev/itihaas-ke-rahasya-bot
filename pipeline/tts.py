import asyncio
import re
import subprocess
import time
from pathlib import Path

from . import config


class TTSError(RuntimeError):
    pass


async def _synth(text: str, voice: str, rate: str, pitch: str, mp3_path: Path) -> list[tuple[float, float, str]]:
    import edge_tts

    try:
        communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:  # older edge-tts versions
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
        except TypeError:
            communicate = edge_tts.Communicate(text, voice, rate=rate)
    cues: list[tuple[float, float, str]] = []
    with open(mp3_path, "wb") as fh:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                fh.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 10_000_000
                end = (chunk["offset"] + chunk["duration"]) / 10_000_000
                cues.append((start, end, chunk["text"]))
    return cues


def split_sentences(text: str) -> list[str]:
    """Split narration into sentences on Hindi danda, question mark, exclamation and full stop."""
    parts = re.split(r"(?<=[।?!.])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _gap_mp3(gap: float, out_path: Path) -> None:
    proc = subprocess.run(
        [
            config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
            "-t", f"{gap:.3f}", "-c:a", "libmp3lame", "-b:a", "64k",
            str(out_path),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        raise TTSError("Could not make sentence pause.")


def _synth_with_pauses(
    text: str, voice: str, rate: str, pitch: str, mp3_path: Path, sentences: list[str]
) -> list[tuple[float, float, str]]:
    """Synthesize each sentence, add short silent pauses, and join them into one MP3."""
    work = mp3_path.parent / f"{mp3_path.stem}_parts"
    work.mkdir(parents=True, exist_ok=True)
    try:
        files: list[Path] = []
        cues: list[tuple[float, float, str]] = []
        offset = 0.0
        for index, sentence in enumerate(sentences):
            part = work / f"s_{index:02d}.mp3"
            part_cues = asyncio.run(_synth(sentence, voice, rate, pitch, part))
            if not part.exists() or part.stat().st_size <= 1000 or not part_cues:
                raise TTSError("Empty audio for a sentence.")
            files.append(part)
            for start, end, word in part_cues:
                cues.append((offset + start, offset + end, word))
            offset += mp3_duration(part)
            if index < len(sentences) - 1:
                gap = config.TTS_QUESTION_GAP if sentence.rstrip().endswith(("?", "!")) else config.TTS_SENTENCE_GAP
                if gap > 0:
                    sil = work / f"g_{index:02d}.mp3"
                    _gap_mp3(gap, sil)
                    files.append(sil)
                    offset += gap
        list_file = work / "list.txt"
        list_file.write_text("".join(f"file '{f.name}'\n" for f in files), encoding="utf-8")
        proc = subprocess.run(
            [
                config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", list_file.name,
                "-c:a", "libmp3lame", "-b:a", "64k", "-ar", "24000", "-ac", "1",
                str(mp3_path.resolve()),
            ],
            cwd=str(work),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if proc.returncode != 0 or not mp3_path.exists():
            raise TTSError("Could not join sentence audio.")
        return cues
    finally:
        for child in work.glob("*"):
            child.unlink(missing_ok=True)
        work.rmdir()


def synthesize(text: str, mp3_path: Path, voice: str | None = None, rate: str | None = None) -> list[tuple[float, float, str]]:
    """Create MP3 narration for one scene. Returns word timings (start, end, word)."""
    voice = voice or config.TTS_VOICE
    rate = rate or config.TTS_RATE
    pitch = config.TTS_PITCH
    sentences = split_sentences(text)
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            if len(sentences) > 1:
                try:
                    cues = _synth_with_pauses(text, voice, rate, pitch, mp3_path, sentences)
                    if mp3_path.exists() and mp3_path.stat().st_size > 1000 and cues:
                        return cues
                except Exception as exc:
                    last_error = exc  # fall back to one-piece synthesis below
            cues = asyncio.run(_synth(text, voice, rate, pitch, mp3_path))
            if mp3_path.exists() and mp3_path.stat().st_size > 1000 and cues:
                return cues
            last_error = TTSError("Empty audio from edge-tts.")
        except Exception as exc:
            last_error = exc
        time.sleep(3 * (attempt + 1))
    raise TTSError(f"Voice generation failed: {last_error}")


def mp3_duration(path: Path) -> float:
    from mutagen.mp3 import MP3

    return float(MP3(str(path)).info.length)


def group_cues(cues: list[tuple[float, float, str]], max_chars: int = 58, max_sec: float = 3.8) -> list[tuple[float, float, str]]:
    """Merge word timings into short subtitle lines."""
    blocks: list[tuple[float, float, str]] = []
    current: list[tuple[float, float, str]] = []
    start = 0.0
    end = 0.0

    def joined_len(items: list[tuple[float, float, str]]) -> int:
        return len(" ".join(w for _, _, w in items))

    for s, e, word in cues:
        if current and (joined_len(current) + 1 + len(word) > max_chars or e - start > max_sec):
            blocks.append((start, end, " ".join(w for _, _, w in current)))
            current = []
        if not current:
            start = s
        current.append((s, e, word))
        end = e
    if current:
        blocks.append((start, end, " ".join(w for _, _, w in current)))
    return blocks


def srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(blocks: list[tuple[float, float, str]], path: Path) -> None:
    lines = []
    for idx, (start, end, text) in enumerate(blocks, start=1):
        lines.append(f"{idx}\n{srt_time(start)} --> {srt_time(end)}\n{text}\n")
    path.write_text("\n".join(lines), encoding="utf-8")
