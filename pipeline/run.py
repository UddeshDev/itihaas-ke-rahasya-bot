import argparse
import json
import shutil
import sys
import time
import traceback
from datetime import datetime, timezone

from . import config, fonts, images, notify, render, script_gen, state, thumbnail, tts, youtube_upload


def log(message: str) -> None:
    print(f"[yt-bot] {message}", flush=True)


def slugify(text: str) -> str:
    out = "".join(ch.lower() if ch.isalnum() else "-" for ch in str(text))
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")[:50] or "video"


def build_description(script: dict) -> str:
    lines: list[str] = []
    if script.get("description"):
        lines.append(script["description"].strip())
        lines.append("")
    lines.append("इस वीडियो की नैरेशन और तस्वीरें AI की मदद से बनाई गई हैं।")
    lines.append("")
    channel_tag = "#" + "".join(ch for ch in config.CHANNEL_NAME.title() if ch.isalnum())
    lines.append(f"{channel_tag} #इतिहास #रहस्य")
    return "\n".join(lines)


def build_tags(script: dict) -> list[str]:
    base = [
        "itihaas ke rahasya",
        "hindi history",
        "history mysteries hindi",
        "इतिहास",
        "रहस्य",
        "hindi kahani",
        "ancient history hindi",
    ]
    seen: set[str] = set()
    result: list[str] = []
    for tag in list(script.get("tags", [])) + base:
        tag = str(tag).strip()
        key = tag.lower()
        if tag and key not in seen:
            seen.add(key)
            result.append(tag)
    return result[:15]


def run(args: argparse.Namespace) -> int:
    started = time.time()
    dry_run = bool(args.dry_run or config.DRY_RUN)

    queued = args.topic or state.peek_queued_topic()
    source = "cli" if args.topic else (f"queue: {queued}" if queued else "AI")
    log(f"topic source: {source}")

    script = script_gen.generate_script(queued)

    scenes = script["scenes"]
    log(f"title: {script['title']} | scenes: {len(scenes)}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    workdir = config.WORK_ROOT / f"{stamp}-{slugify(script['topic'])}"
    for sub in ("images", "audio", "clips", "fonts"):
        (workdir / sub).mkdir(parents=True, exist_ok=True)

    # ---------- font ----------
    font_path, font_family = fonts.get_font()
    if font_path is None:
        log("warning: no Devanagari font found, thumbnail text may look wrong")
    else:
        shutil.copy(str(font_path), str(workdir / "fonts" / font_path.name))

    # ---------- 1. images ----------
    # One at a time: the free image service allows about 1 image every 45 seconds.
    fallbacks = 0
    for index, scene in enumerate(scenes):
        path = workdir / "images" / f"scene_{index:02d}.jpg"
        kind = images.get_scene_image(scene["image_prompt"], path, seed=1000 + index)
        if kind == "fallback":
            fallbacks += 1
    log(f"images: {len(scenes)} done ({fallbacks} fallback)")

    # ---------- 2. voice + subtitles ----------
    audio_paths = []
    audio_durations: list[float] = []
    subtitle_blocks: list[tuple[float, float, str]] = []
    offset = 0.0

    for index, scene in enumerate(scenes):
        mp3 = workdir / "audio" / f"scene_{index:02d}.mp3"
        cues = tts.synthesize(scene["narration"], mp3)
        speech_end = tts.mp3_duration(mp3)
        m4a = workdir / "audio" / f"scene_{index:02d}.m4a"
        duration = render.pad_scene_audio(mp3, m4a, config.SCENE_PAD_SEC)

        if cues:
            blocks = tts.group_cues(cues)
        else:
            blocks = [(0.0, speech_end, scene["narration"][:58])]
        for start, end, text in blocks:
            subtitle_blocks.append((offset + start, offset + min(end, speech_end), text))

        audio_paths.append(m4a)
        audio_durations.append(duration)
        offset += duration
        log(f"voice: scene {index + 1}/{len(scenes)} {duration:.1f}s")

    srt_path = workdir / "subs.srt"
    tts.write_srt(subtitle_blocks, srt_path)

    # ---------- 3. video clips ----------
    clip_paths = []
    for index in range(len(scenes)):
        frames = max(config.FPS, int(round(audio_durations[index] * config.FPS)))
        clip = workdir / "clips" / f"clip_{index:02d}.mp4"
        render.render_clip(
            workdir / "images" / f"scene_{index:02d}.jpg",
            clip,
            frames,
            index % 4,
            workdir,
        )
        clip_paths.append(clip)
        log(f"clip: {index + 1}/{len(scenes)} ({frames} frames)")

    clips_txt = workdir / "clips.txt"
    clips_txt.write_text(
        "".join(f"file '{p.relative_to(workdir).as_posix()}'\n" for p in clip_paths),
        encoding="utf-8",
    )
    silent_video = workdir / "silent.mp4"
    render.concat_files(clips_txt, silent_video, workdir, copy_video=True)

    audio_txt = workdir / "audio.txt"
    audio_txt.write_text(
        "".join(f"file '{p.relative_to(workdir).as_posix()}'\n" for p in audio_paths),
        encoding="utf-8",
    )
    narration = workdir / "narration.m4a"
    render.concat_files(audio_txt, narration, workdir, copy_video=False)

    final_video = workdir / "final.mp4"
    burned = render.mux_final(silent_video, narration, srt_path, final_video, workdir, font_family)
    log(f"render: done, duration {offset:.0f}s, subtitles burned: {burned}")

    # ---------- 4. thumbnail ----------
    thumb_path = workdir / "thumbnail.jpg"
    thumbnail.make_thumbnail(
        workdir / "images" / "scene_00.jpg",
        script["thumbnail_text"],
        thumb_path,
        str(font_path) if font_path else None,
        config.CHANNEL_NAME,
    )
    log("thumbnail: done")

    # ---------- 5. copy results ----------
    description = build_description(script)
    tags = build_tags(script)
    out_dir = config.OUTPUT_DIR / workdir.name
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(final_video, out_dir / "video.mp4")
    shutil.copy2(thumb_path, out_dir / "thumbnail.jpg")
    shutil.copy2(srt_path, out_dir / "hi.srt")
    (out_dir / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "meta.json").write_text(
        json.dumps({"title": script["title"], "description": description, "tags": tags}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # ---------- 6. upload ----------
    if dry_run:
        log(f"DRY_RUN: upload skipped. Files are in {out_dir}")
        notify.notify(f"DRY RUN complete: {script['title']}")
        return 0

    video_id = youtube_upload.upload_video(
        final_video, thumb_path, srt_path, script["title"], description, tags
    )
    url = f"https://youtu.be/{video_id}"
    state.save_video(
        {
            "id": video_id,
            "title": script["title"],
            "topic": script["topic"],
            "url": url,
            "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scenes": len(scenes),
            "duration_sec": round(offset, 1),
        }
    )
    if queued and not args.topic:
        state.drop_queued_topic(queued)
    log(f"uploaded: {url} (total {time.time() - started:.0f}s)")
    notify.notify(f"New video published: {script['title']}\n{url}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Fully automatic Hindi YouTube video bot")
    parser.add_argument("--topic", default="", help="Use this exact topic instead of the queue / AI idea")
    parser.add_argument("--dry-run", action="store_true", help="Build the video but do not upload it")
    args = parser.parse_args()

    try:
        return run(args)
    except Exception as exc:
        traceback.print_exc()
        notify.notify(f"Video pipeline FAILED: {type(exc).__name__}: {str(exc)[:300]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
