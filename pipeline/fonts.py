import os
import urllib.request
from pathlib import Path

from . import config

# Font files that cover Hindi (Devanagari) and are free to use.
FONT_SOURCES = [
    (
        "NotoSansDevanagari-Bold.ttf",
        "Noto Sans Devanagari",
        [
            "https://raw.githubusercontent.com/notofonts/notofonts.github.io/main/fonts/NotoSansDevanagari/hinted/ttf/NotoSansDevanagari-Bold.ttf",
            "https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf",
        ],
    ),
    (
        "Hind-Bold.ttf",
        "Hind",
        ["https://github.com/google/fonts/raw/main/ofl/hind/Hind-Bold.ttf"],
    ),
]

SYSTEM_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/hind/Hind-Bold.ttf",
]


def _download(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = resp.read()
        if len(data) < 20_000 or data[:4] not in (b"\x00\x01\x00\x00", b"true", b"OTTO", b"ttcf"):
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def get_font() -> tuple[Path | None, str]:
    """Return (font_path, subtitle_font_family). Downloads the font once and caches it."""
    env_font = os.environ.get("THUMB_FONT", "").strip()
    if env_font and Path(env_font).exists():
        family = os.environ.get("THUMB_FONT_FAMILY", "").strip() or "Noto Sans Devanagari"
        return Path(env_font), family

    for fname, family, urls in FONT_SOURCES:
        dest = config.FONTS_DIR / fname
        if dest.exists() and dest.stat().st_size > 20_000:
            return dest, family
        for url in urls:
            if _download(url, dest):
                return dest, family

    for path in SYSTEM_FONTS:
        if Path(path).exists():
            family = "Noto Sans Devanagari" if "NotoSansDevanagari" in path else "Hind"
            return Path(path), family

    return None, "Noto Sans Devanagari"
