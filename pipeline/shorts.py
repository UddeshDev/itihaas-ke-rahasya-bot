import subprocess
from pathlib import Path

from . import config

SHORT_WIDTH = 1080
SHORT_HEIGHT = 1920


class ShortError(RuntimeError):
    pass


def pick_short_scenes(scene_count: int, count: int) -> list[int]:
    """Pick scenes spread across the video. The last scene (outro / subscribe ask) is skipped."""
    usable = max(0, scene_count - 1)
    count = max(0, min(count, usable))
    if count == 0:
        return []
    if count == 1:
        return [0]
    step = (usable - 1) / (count - 1)
    picked: list[int] = []
    for i in range(count):
        idx = int(round(i * step))
        while idx in picked:
            idx = (idx + 1) % usable
        picked.append(idx)
    return picked


def ass_time(seconds: float) -> str:
    cs = int(round(max(0.0, seconds) * 100))
    h, rem = divmod(cs, 360_000)
    m, rem = divmod(rem, 6_000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def write_ass(blocks: list[tuple[float, float, str]], path: Path, font_family: str) -> None:
    """Write subtitle blocks as a 1080x1920 ASS file with fixed pixel sizes (no SRT scaling guesswork)."""
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {SHORT_WIDTH}",
        f"PlayResY: {SHORT_HEIGHT}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{font_family},78,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        "-1,0,0,0,100,100,0,0,1,6,0,2,50,50,350,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for start, end, text in blocks:
        clean = str(text).replace("{", "(").replace("}", ")").replace("\n", " ").strip()
        if not clean:
            continue
        if end <= start:
            end = start + 0.5
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{clean}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_short(
    image_path: Path,
    audio_path: Path,
    ass_path: Path,
    out_path: Path,
    workdir: Path,
    duration: float,
    font_family: str,
) -> float:
    """Render a vertical 1080x1920 short: blurred background, clear picture on top, big subtitles below."""
    length = max(1.0, min(float(config.SHORTS_MAX_SEC), float(duration)))
    subs_rel = ass_path.relative_to(workdir).as_posix()
    filt = (
        "[0:v]split=2[bgsrc][fgsrc];"
        f"[bgsrc]scale={SHORT_WIDTH}:{SHORT_HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={SHORT_WIDTH}:{SHORT_HEIGHT},gblur=sigma=35,eq=brightness=-0.15:saturation=0.9[bg];"
        f"[fgsrc]scale={SHORT_WIDTH}:-2[fg];"
        "[bg][fg]overlay=0:300[comp];"
        f"[comp]subtitles={subs_rel}:fontsdir=fonts,scale=out_range=tv,format=yuv420p[v]"
    )
    args = [
        config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", str(config.FPS), "-t", f"{length:.3f}",
        "-i", str(image_path.relative_to(workdir)),
        "-i", str(audio_path.relative_to(workdir)),
        "-filter_complex", filt,
        "-map", "[v]", "-map", "1:a",
        "-t", f"{length:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-movflags", "+faststart",
        str(out_path.relative_to(workdir)),
    ]
    proc = subprocess.run(
        args,
        cwd=str(workdir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        raise ShortError(f"Short render failed: {(proc.stderr or '')[-1200:]}")
    return length
