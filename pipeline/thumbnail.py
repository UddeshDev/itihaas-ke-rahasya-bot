from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config
from .images import cover_image

LATIN_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def _load_font(font_path: str | None, size: int) -> ImageFont.FreeTypeFont:
    if font_path:
        try:
            return ImageFont.truetype(font_path, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _load_latin_font(size: int) -> ImageFont.FreeTypeFont:
    for path in LATIN_FONTS:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    return _load_font(None, size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        if draw.textlength(test, font=font) <= max_width or not current:
            current = test
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def make_thumbnail(
    image_path: Path,
    text: str,
    out_path: Path,
    font_path: str | None = None,
    channel_name: str | None = None,
) -> None:
    width = config.VIDEO_WIDTH
    height = config.VIDEO_HEIGHT
    channel_name = channel_name or config.CHANNEL_NAME

    img = Image.open(image_path).convert("RGB")
    img = cover_image(img, width, height)
    img = img.point(lambda v: int(v * 0.92))

    # Dark gradient at the bottom so the text stays readable.
    gradient = Image.linear_gradient("L").resize((width, height))
    gradient = gradient.point(lambda v: min(235, int(v * 1.05)))
    black = Image.new("RGB", (width, height), (6, 6, 10))
    img = Image.composite(black, img, gradient)

    draw = ImageDraw.Draw(img)
    margin_x = 56
    max_text_width = width - margin_x * 2
    text = " ".join(text.split()) or "इतिहास का रहस्य"

    font = None
    lines: list[str] = []
    for size in range(108, 38, -4):
        candidate = _load_font(font_path, size)
        wrapped = _wrap(draw, text, candidate, max_text_width)
        if len(wrapped) <= 2 and all(draw.textlength(line, font=candidate) <= max_text_width for line in wrapped):
            font = candidate
            lines = wrapped
            break
    if font is None:
        font = _load_font(font_path, 56)
        lines = _wrap(draw, text, font, max_text_width)[:3]

    line_height = int(font.size * 1.22) if hasattr(font, "size") else 66
    block_height = line_height * len(lines)
    bottom_margin = 46
    top = height - bottom_margin - block_height
    for i, line in enumerate(lines):
        draw.text(
            (margin_x, top + i * line_height),
            line,
            font=font,
            fill=(255, 255, 255),
            stroke_width=max(3, font.size // 14 if hasattr(font, "size") else 4),
            stroke_fill=(0, 0, 0),
        )

    # Channel badge at top-left.
    badge_font = _load_latin_font(28)
    badge_text = channel_name
    pad_x, pad_y = 16, 8
    text_w = draw.textlength(badge_text, font=badge_font)
    box = (28, 26, 28 + text_w + pad_x * 2, 26 + 30 + pad_y * 2)
    draw.rounded_rectangle(box, radius=10, fill=(200, 30, 30))
    draw.text((28 + pad_x, 26 + pad_y - 2), badge_text, font=badge_font, fill=(255, 255, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "JPEG", quality=88)
