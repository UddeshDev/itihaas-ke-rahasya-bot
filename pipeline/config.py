import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

STATE_FILE = ROOT / "state" / "history.json"
QUEUE_FILE = ROOT / "topics_queue.json"
ASSETS_DIR = ROOT / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"


def _str(name: str, default: str) -> str:
    """Read a text setting. Empty values (for example unset GitHub variables) use the default."""
    return os.environ.get(name, "").strip() or default


WORK_ROOT = Path(_str("WORK_DIR", str(ROOT / "work")))
OUTPUT_DIR = Path(_str("OUTPUT_DIR", str(ROOT / "output")))

# Channel
CHANNEL_NAME = _str("CHANNEL_NAME", "Itihaas Ke Rahasya")

# Script
GEMINI_API_KEY = _str("GEMINI_API_KEY", "")
GEMINI_MODEL = _str("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODELS = _str(
    "GEMINI_FALLBACK_MODELS",
    "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.1-flash-lite,gemini-2.5-flash-lite",
)
SCENE_COUNT = int(_str("SCENE_COUNT", "10"))
TARGET_WORDS = int(_str("TARGET_WORDS", "950"))

# Voice
TTS_VOICE = _str("TTS_VOICE", "hi-IN-MadhurNeural")
TTS_RATE = _str("TTS_RATE", "-3%")
TTS_PITCH = _str("TTS_PITCH", "-2Hz")
# Small silences between sentences make the voice sound more natural.
TTS_SENTENCE_GAP = float(_str("TTS_SENTENCE_GAP", "0.15"))
TTS_QUESTION_GAP = float(_str("TTS_QUESTION_GAP", "0.35"))
SCENE_PAD_SEC = float(_str("SCENE_PAD_SEC", "0.35"))

# Video
VIDEO_WIDTH = int(_str("VIDEO_WIDTH", "1280"))
VIDEO_HEIGHT = int(_str("VIDEO_HEIGHT", "720"))
FPS = int(_str("FPS", "25"))

# Shorts (vertical clips cut from each video and uploaded automatically)
SHORTS_ENABLED = _str("SHORTS_ENABLED", "1") == "1"
SHORTS_COUNT = int(_str("SHORTS_COUNT", "3"))
SHORTS_MAX_SEC = float(_str("SHORTS_MAX_SEC", "58"))

# YouTube OAuth
YT_CLIENT_ID = _str("YT_CLIENT_ID", "")
YT_CLIENT_SECRET = _str("YT_CLIENT_SECRET", "")
YT_REFRESH_TOKEN = _str("YT_REFRESH_TOKEN", "")
YT_PRIVACY = _str("YT_PRIVACY", "public")

# Optional alerts
TELEGRAM_BOT_TOKEN = _str("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = _str("TELEGRAM_CHAT_ID", "")

DRY_RUN = _str("DRY_RUN", "0") == "1"
FFMPEG = _str("FFMPEG_BIN", "ffmpeg")
