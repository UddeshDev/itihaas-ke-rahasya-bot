import subprocess
from pathlib import Path

from . import config


class RenderError(RuntimeError):
    pass


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        tail = (proc.stderr or "")[-1500:]
        raise RenderError(f"Command failed ({args[0]}): {tail}")
    return proc


def m4a_duration(path: Path) -> float:
    from mutagen.mp4 import MP4

    return float(MP4(str(path)).info.length)


def pad_scene_audio(mp3_path: Path, m4a_path: Path, pad_sec: float) -> float:
    """Re-encode one scene MP3 to M4A with a short silence at the end. Returns duration."""
    _run(
        [
            config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp3_path),
            "-af", f"apad=pad_dur={pad_sec}",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
            str(m4a_path),
        ]
    )
    return m4a_duration(m4a_path)


def render_clip(image_path: Path, out_path: Path, frames: int, mode: int, workdir: Path) -> None:
    """Turn a still image into a video clip with a slow zoom / pan."""
    width, height = config.VIDEO_WIDTH, config.VIDEO_HEIGHT
    frames = max(1, int(frames))
    step = 0.15 / frames
    cx = "iw/2-(iw/zoom/2)"
    cy = "ih/2-(ih/zoom/2)"
    if mode == 0:  # zoom in, centre
        z, x, y = f"min(zoom+{step:.6f},1.15)", cx, cy
    elif mode == 1:  # zoom out, centre
        z, x, y = f"if(lte(on,1),1.15,max(zoom-{step:.6f},1.0))", cx, cy
    elif mode == 2:  # zoom in, pan left to right
        z, x, y = f"min(zoom+{step:.6f},1.15)", f"(iw-iw/zoom)*on/{frames}", cy
    else:  # zoom in, pan right to left
        z, x, y = f"min(zoom+{step:.6f},1.15)", f"(iw-iw/zoom)*(1-on/{frames})", cy

    vf = (
        "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={width}x{height}:fps={config.FPS},"
        "eq=contrast=1.06:saturation=1.10,vignette=PI/6,format=yuv420p"
    )
    _run(
        [
            config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(image_path.relative_to(workdir)),
            "-vf", vf, "-frames:v", str(frames), "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            str(out_path.relative_to(workdir)),
        ],
        cwd=workdir,
    )


def concat_files(list_file: Path, out_path: Path, workdir: Path, copy_video: bool = True) -> None:
    args = [
        config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(list_file.relative_to(workdir)),
    ]
    if copy_video:
        args += ["-c", "copy"]
    args.append(str(out_path.relative_to(workdir)))
    _run(args, cwd=workdir)


def mux_final(
    silent_video: Path,
    narration: Path,
    subs: Path | None,
    out_path: Path,
    workdir: Path,
    font_family: str,
) -> bool:
    """Combine picture + voice + burned subtitles. Returns True when subtitles were burned."""
    if subs is not None and subs.exists():
        style = (
            f"FontName={font_family},FontSize=16,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=0,"
            "MarginV=34,Alignment=2"
        )
        vf = f"subtitles={subs.name}:fontsdir=fonts:force_style='{style}'"
        try:
            _run(
                [
                    config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(silent_video.relative_to(workdir)),
                    "-i", str(narration.relative_to(workdir)),
                    "-vf", vf,
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                    "-c:a", "copy", "-shortest", "-movflags", "+faststart",
                    str(out_path.relative_to(workdir)),
                ],
                cwd=workdir,
            )
            return True
        except RenderError:
            pass  # retry below without burned subtitles

    _run(
        [
            config.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(silent_video.relative_to(workdir)),
            "-i", str(narration.relative_to(workdir)),
            "-c", "copy", "-shortest", "-movflags", "+faststart",
            str(out_path.relative_to(workdir)),
        ],
        cwd=workdir,
    )
    return False
