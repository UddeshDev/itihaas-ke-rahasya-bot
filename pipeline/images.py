import hashlib
import io
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from . import config

POLLINATIONS = "https://image.pollinations.ai/prompt/{prompt}"


def _open_binary(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _save_cropped(data: bytes, out_path: Path, width: int, height: int) -> bool:
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
        img = cover_image(img, width, height)
        # Trim the bottom strip (small service watermark) and scale back to 16:9.
        trim = int(height * 0.055)
        img = img.crop((0, 0, width, height - trim)).resize((width, height), Image.LANCZOS)
        img.save(out_path, "JPEG", quality=90)
        return out_path.stat().st_size > 8000
    except Exception:
        return False


def cover_image(img: Image.Image, width: int, height: int) -> Image.Image:
    """Crop and resize an image to fill width x height without stretching it."""
    src_ratio = img.width / img.height
    dst_ratio = width / height
    if src_ratio > dst_ratio:
        new_w = int(img.height * dst_ratio)
        left = (img.width - new_w) // 2
        img = img.crop((left, 0, left + new_w, img.height))
    else:
        new_h = int(img.width / dst_ratio)
        top = (img.height - new_h) // 2
        img = img.crop((0, top, img.width, top + new_h))
    return img.resize((width, height), Image.LANCZOS)


def polish_prompt(prompt: str) -> str:
    extra = (
        "hyper realistic 3D render, cinematic scene, volumetric lighting, depth of field, "
        "highly detailed textures, Unreal Engine 5 quality, no text, no watermark"
    )
    return f"{prompt.strip()}, {extra}"


def _rate_limit_wait(exc: urllib.error.HTTPError) -> int | None:
    """For an HTTP 402 free-limit reply, return how many seconds the service asks us to wait."""
    try:
        body = exc.read().decode("utf-8", "ignore")
    except Exception:
        body = ""
    if "FREE_LIMIT" not in body and exc.code != 402:
        return None
    match = re.search(r"Retry after (\d+)s", body)
    if match:
        return int(match.group(1))
    retry_after = exc.headers.get("retry-after") if exc.headers else None
    if retry_after and str(retry_after).isdigit():
        return int(retry_after)
    return 45


def fetch_image(prompt: str, out_path: Path, seed: int | None = None) -> bool:
    """Try the free Pollinations image endpoint. Returns True when an image was saved.

    The anonymous free tier allows about one image per 45 seconds, so on a 402
    FREE_LIMIT reply we wait the requested time and try again.
    """
    width = config.VIDEO_WIDTH
    height = config.VIDEO_HEIGHT
    if seed is None:
        seed = random.randint(1, 2_000_000_000)
    params = urllib.parse.urlencode(
        {"width": width, "height": height, "seed": seed, "nologo": "true"}
    )
    url = POLLINATIONS.format(prompt=urllib.parse.quote(polish_prompt(prompt), safe="")) + "?" + params

    failures = 0
    rate_waits = 0
    while failures < 4 and rate_waits < 12:
        try:
            data = _open_binary(url, timeout=120)
            if _save_cropped(data, out_path, width, height):
                return True
            failures += 1
        except urllib.error.HTTPError as exc:
            wait = _rate_limit_wait(exc)
            if wait is not None:
                rate_waits += 1
                time.sleep(min(max(wait + 3, 8), 70))
                continue
            failures += 1
        except Exception:
            failures += 1
        time.sleep(5 * failures)
    return False


def fallback_image(prompt: str, out_path: Path) -> None:
    """Create a dark cinematic-looking placeholder when image generation fails."""
    width, height = config.VIDEO_WIDTH, config.VIDEO_HEIGHT
    digest = hashlib.sha256(prompt.encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))

    top = (rng.randint(10, 35), rng.randint(12, 35), rng.randint(30, 60))
    bottom = (rng.randint(60, 130), rng.randint(40, 80), rng.randint(20, 50))
    base = Image.new("RGB", (width, height), top)
    grad = Image.linear_gradient("L").resize((width, height))
    layer = Image.new("RGB", (width, height), bottom)
    base = Image.composite(layer, base, grad)

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for _ in range(5):
        cx = rng.randint(0, width)
        cy = rng.randint(int(height * 0.25), height)
        r = rng.randint(90, 280)
        color = (rng.randint(180, 255), rng.randint(120, 200), rng.randint(40, 110), rng.randint(18, 45))
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    overlay = overlay.filter(ImageFilter.GaussianBlur(60))
    base = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")

    vignette = Image.new("L", (width, height), 0)
    vdraw = ImageDraw.Draw(vignette)
    vdraw.ellipse((-width * 0.25, -height * 0.35, width * 1.25, height * 1.35), fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(140))
    dark = Image.new("RGB", (width, height), (4, 4, 8))
    base = Image.composite(base, dark, vignette)
    base.save(out_path, "JPEG", quality=90)


def get_scene_image(prompt: str, out_path: Path, seed: int | None = None) -> str:
    """Fetch an image, fall back to a generated placeholder. Returns 'ai' or 'fallback'."""
    if fetch_image(prompt, out_path, seed=seed):
        return "ai"
    fallback_image(prompt, out_path)
    return "fallback"
