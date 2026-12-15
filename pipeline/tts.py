import asyncio
import time
from pathlib import Path

from . import config


class TTSError(RuntimeError):
    pass


async def _synth(text: str, voice: str, rate: str, mp3_path: Path) -> list[tuple[float, float, str]]:
    import edge_tts

    try:
        communicate = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:  # older edge-tts versions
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


def synthesize(text: str, mp3_path: Path, voice: str | None = None, rate: str | None = None) -> list[tuple[float, float, str]]:
    """Create MP3 narration for one scene. Returns word timings (start, end, word)."""
    voice = voice or config.TTS_VOICE
    rate = rate or config.TTS_RATE
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            cues = asyncio.run(_synth(text, voice, rate, mp3_path))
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
