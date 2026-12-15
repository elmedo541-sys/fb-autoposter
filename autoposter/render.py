"""Draws post images and reel slides with Pillow."""
from __future__ import annotations

import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

FONTS = Path(__file__).resolve().parent / "fonts"
NOTO = FONTS / "NotoSans.ttf"   # variable font; covers Filipino text and the peso sign
BOLD, REGULAR = "Bold", "Regular"
FEED_SIZE = (1080, 1350)   # 4:5, the tallest size the Facebook feed shows uncropped
REEL_SIZE = (1080, 1920)   # 9:16


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(NOTO), size)
    f.set_variation_by_name(weight)
    return f


def drawable(text: str) -> str:
    """Remove emoji and pictographs (the font cannot draw them); they stay in the caption."""
    keep = "".join(ch for ch in text
                   if ord(ch) <= 0xFFFF and unicodedata.category(ch) not in ("So", "Cs", "Co")
                   and ch not in "\ufe0f\u200d")
    return "\n".join(" ".join(line.split()) for line in keep.split("\n")).strip()


def wrap(text: str, fnt: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}".strip()
            if fnt.getlength(trial) <= width or not line:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return [l for l in lines if l] or [""]


def fit_text(text: str, path: str, width: int, max_height: int, start: int, minimum: int = 34):
    """Largest font size (down to minimum) whose wrapped text fits the box."""
    text = drawable(text)
    size = start
    while True:
        fnt = font(path, size)
        lines = wrap(text, fnt, width)
        height = len(lines) * int(size * 1.25)
        if height <= max_height or size <= minimum:
            return fnt, lines, int(size * 1.25)
        size -= 4


def drawn_background(size: tuple[int, int], colors: list[str]) -> Image.Image:
    """Diagonal gradient + vignette, used when there is no stock photo."""
    w, h = size
    c1, c2 = hex_rgb(colors[0]), hex_rgb(colors[1] if len(colors) > 1 else colors[0])
    small = Image.new("RGB", (2, 2))
    small.putdata([c1, c2, c2, c1])
    img = small.resize(size, Image.BILINEAR)
    vignette = Image.new("L", size, 0)
    ImageDraw.Draw(vignette).ellipse((-w * 0.3, -h * 0.2, w * 1.3, h * 1.2), fill=255)
    vignette = vignette.resize((w // 8, h // 8)).filter(ImageFilter.GaussianBlur(20)).resize(size)
    img = Image.composite(img, Image.new("RGB", size, (0, 0, 0)), vignette)
    # two soft accent rings so a photo-less background is not flat
    accent = hex_rgb(colors[-1])
    rings = Image.new("RGBA", size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rings)
    rd.ellipse((w * 0.45, -h * 0.12, w * 1.35, h * 0.42), outline=accent + (70,), width=6)
    rd.ellipse((w * 0.62, h * 0.02, w * 1.2, h * 0.3), outline=accent + (40,), width=3)
    return Image.alpha_composite(img.convert("RGBA"), rings).convert("RGB")


def photo_background(path: Path, size: tuple[int, int]) -> Image.Image:
    with Image.open(path) as im:
        return ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), size, Image.LANCZOS)


def darken_bottom(img: Image.Image, strength: int = 215) -> Image.Image:
    """Dark gradient from the middle down so white text is always readable."""
    w, h = img.size
    grad = Image.linear_gradient("L").resize((w, h))
    grad = grad.point(lambda v: int(max(0, v - 60) * strength / 195))
    shade = Image.new("RGB", (w, h), (0, 0, 0))
    out = Image.composite(shade, img, grad)
    return Image.blend(out, Image.new("RGB", (w, h), (0, 0, 0)), 0.25)


def render_feed_image(post: dict, page_name: str, colors: list[str], out: Path, bg_photo: Path | None = None) -> Path:
    w, h = FEED_SIZE
    img = photo_background(bg_photo, FEED_SIZE) if bg_photo else drawn_background(FEED_SIZE, colors)
    img = darken_bottom(img)
    d = ImageDraw.Draw(img)
    accent = hex_rgb(colors[-1])
    pad = 80
    hfnt, hlines, hstep = fit_text(post["headline"], BOLD, w - 2 * pad, 560, 96)
    sfnt, slines, sstep = fit_text(post.get("subtext", ""), REGULAR, w - 2 * pad, 220, 44, 30)
    if not post.get("subtext"):
        slines = []
    block = len(hlines) * hstep + 30 + len(slines) * sstep
    y = h - 150 - block
    d.rectangle((pad, y - 40, pad + 120, y - 30), fill=accent)
    for line in hlines:
        d.text((pad, y), line, font=hfnt, fill=(255, 255, 255))
        y += hstep
    y += 30
    for line in slines:
        d.text((pad, y), line, font=sfnt, fill=(225, 225, 225))
        y += sstep
    d.text((pad, h - 100), drawable(page_name), font=font(BOLD, 34), fill=accent)
    img.save(out, "JPEG", quality=92)
    return out


def render_reel_slide(text: str, index: int, total: int, page_name: str, colors: list[str], out: Path) -> Path:
    """Transparent 1080x1920 overlay: a text card in the middle, page name and progress dots."""
    w, h = REEL_SIZE
    img = Image.new("RGBA", REEL_SIZE, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    accent = hex_rgb(colors[-1])
    pad, box_w = 70, w - 140
    size = 84 if index == 0 else 64
    fnt, lines, step = fit_text(text, BOLD, box_w - 2 * pad, 900, size, 40)
    box_h = len(lines) * step + 2 * pad
    top = (h - box_h) // 2
    d.rounded_rectangle((70, top, 70 + box_w, top + box_h), radius=40, fill=(0, 0, 0, 165))
    d.rectangle((70 + pad, top + 36, 70 + pad + 100, top + 44), fill=accent + (255,))
    y = top + pad
    for line in lines:
        lw = fnt.getlength(line)
        d.text(((w - lw) / 2, y), line, font=fnt, fill=(255, 255, 255, 255))
        y += step
    nfnt = font(BOLD, 40)
    page_name = drawable(page_name)
    nw = nfnt.getlength(page_name)
    d.text(((w - nw) / 2, h - 330), page_name, font=nfnt, fill=accent + (255,))
    dot, gap = 16, 14
    x = (w - (total * dot + (total - 1) * gap)) / 2
    for i in range(total):
        fill = (255, 255, 255, 255) if i <= index else (255, 255, 255, 90)
        d.ellipse((x, h - 250, x + dot, h - 250 + dot), fill=fill)
        x += dot + gap
    img.save(out, "PNG")
    return out
