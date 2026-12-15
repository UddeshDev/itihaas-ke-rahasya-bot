# Itihaas Ke Rahasya — Free YouTube Automation Bot

Bot har din khud ek Hindi video banata hai aur YouTube pe upload karta hai.
Koi monthly kharcha nahi. Sab kuch GitHub Actions pe chalta hai.

## Kya-kya hota hai (pipeline)

1. **Topic + script** — Gemini free API naya topic chunta hai aur Hindi script likhta hai (title, description, tags, thumbnail text, 10 scenes).
2. **Voice** — `edge-tts` se Hindi narration (`hi-IN-MadhurNeural`). Har scene ka MP3 aur word timings.
3. **Images** — Har scene ke liye free AI image (Pollinations). Fail ho to bot khud ek dark placeholder image bana leta hai.
4. **Video** — FFmpeg images pe slow zoom/pan lagata hai, voice jodta hai, Hindi subtitles burn karta hai. 720p MP4.
5. **Thumbnail** — Pillow se Hindi text wala thumbnail.
6. **Upload** — YouTube Data API se upload, thumbnail set, Hindi captions (SRT) add. Phir history file update hoti hai.
7. **Schedule** — GitHub Actions cron: roz 7:00 PM IST (13:30 UTC). History commit se repo active rehta hai, isliye GitHub 60 din baad cron band nahi karta.

## Files

```
.github/workflows/daily_video.yml  -> daily schedule + manual run
pipeline/run.py                    -> main entry point
pipeline/script_gen.py             -> Gemini se script
pipeline/tts.py                    -> edge-tts voice + subtitles
pipeline/images.py                 -> Pollinations image + fallback
pipeline/thumbnail.py              -> thumbnail
pipeline/render.py                 -> FFmpeg clips, concat, mux
pipeline/youtube_upload.py         -> upload + thumbnail + captions
pipeline/state.py                  -> history + topic queue
auth_youtube.py                    -> one-time refresh token lene ka script
topics_queue.json                  -> apne topics yahan add karo (optional)
state/history.json                 -> bot khud update karta hai
```

Poora setup guide (Hindi) `SETUP.md` me hai.
