"""Flat cartoon scenes for story reels: backgrounds, characters and text layers, drawn with Pillow."""
from __future__ import annotations

import math
import random
from functools import lru_cache

from PIL import Image, ImageDraw

from .render import BOLD, drawable, fit_text, font, hex_rgb

W, H = 1080, 1920
GROUND_Y = 1180          # where characters stand
INK = (43, 43, 43)
LINE = 6

BACKGROUNDS = ("desert_city", "province", "city_street", "home", "airport",
               "store", "office", "beach", "night", "school", "market")
EXPRESSIONS = ("happy", "sad", "worried", "surprised", "neutral", "angry", "crying", "proud")
POSES = ("stand", "wave", "celebrate", "think")
HATS = ("none", "hard_hat", "cap", "bandana", "graduation")
SKINS = {"light": "#F1C27D", "medium": "#C68642", "dark": "#8D5524"}
HAIR_STYLES = ("short", "long", "bun", "bald")


# ----------------------------------------------------------------- backgrounds
def _sky(d, top, bottom, h):
    for y in range(0, h, 8):
        t = y / h
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.rectangle((0, y, W, y + 8), fill=c)


def _sun(d, x, y, r=110, color=(255, 214, 90)):
    d.ellipse((x - r, y - r, x + r, y + r), fill=color)


def _cloud(d, x, y, s=1.0):
    for dx, dy, r in ((0, 0, 50), (55, -20, 60), (115, 0, 48), (60, 15, 50)):
        r = int(r * s)
        d.ellipse((x + dx * s - r, y + dy * s - r, x + dx * s + r, y + dy * s + r), fill=(255, 255, 255))


def _box_building(d, x, y, w, h, color, door=True, windows=0, win_color=(150, 200, 235)):
    d.rectangle((x, y, x + w, h), fill=color, outline=INK, width=LINE)
    if windows:
        cols = max(1, w // 90)
        for r in range(windows):
            for c in range(cols):
                wx = x + 25 + c * ((w - 50) // cols)
                wy = y + 40 + r * 110
                if wy + 60 < h - 160:
                    d.rectangle((wx, wy, wx + 45, wy + 60), fill=win_color, outline=INK, width=4)
    if door:
        dw = min(80, w // 3)
        d.rectangle((x + w / 2 - dw / 2, h - 150, x + w / 2 + dw / 2, h), fill=(150, 110, 75), outline=INK, width=LINE)


def _palm(d, x, base, h=420):
    d.line((x, base, x + 30, base - h), fill=(140, 95, 55), width=34)
    top = (x + 30, base - h)
    for ang in (-160, -120, -60, -20, 200):
        a = math.radians(ang)
        ex, ey = top[0] + 170 * math.cos(a), top[1] + 90 * math.sin(a) + 40
        d.line((top, (ex, ey)), fill=(60, 150, 70), width=30)
    d.ellipse((top[0] - 25, top[1] - 25, top[0] + 25, top[1] + 25), fill=(120, 85, 50))


def bg_desert_city(d):
    _sky(d, (135, 200, 245), (190, 225, 250), 760)
    _sun(d, 900, 150)
    d.polygon([(0, 700), (300, 610), (650, 690), (1080, 600), (1080, 800), (0, 800)], fill=(232, 190, 120))
    d.rectangle((0, 780, W, H), fill=(242, 202, 140))
    for x, w, h in ((40, 200, 330), (290, 200, 400), (540, 200, 330)):
        _box_building(d, x, 780 - h, w, 780, (222, 200, 170))
    d.rectangle((800, 280, 870, 780), fill=(200, 205, 215), outline=INK, width=LINE)
    d.line((835, 280, 1080, 280), fill=INK, width=LINE)


def bg_province(d):
    _sky(d, (120, 195, 245), (200, 235, 250), 760)
    _sun(d, 170, 170, 95)
    _cloud(d, 650, 180)
    d.polygon([(0, 720), (380, 560), (760, 720)], fill=(90, 160, 95))
    d.polygon([(450, 740), (800, 600), (1080, 720), (1080, 760)], fill=(110, 175, 100))
    d.rectangle((0, 760, W, H), fill=(140, 195, 110))
    # nipa hut
    d.rectangle((560, 560, 930, 800), fill=(205, 160, 100), outline=INK, width=LINE)
    d.polygon([(520, 580), (745, 400), (970, 580)], fill=(170, 125, 70), outline=INK)
    d.rectangle((700, 660, 790, 800), fill=(130, 90, 55), outline=INK, width=LINE)
    d.rectangle((600, 610, 660, 670), fill=(255, 235, 170), outline=INK, width=4)
    _palm(d, 120, 820)


def bg_city_street(d):
    _sky(d, (150, 205, 245), (210, 235, 250), 900)
    _cloud(d, 120, 160, 0.9)
    for x, w, h, c in ((0, 260, 520, (180, 190, 210)), (250, 230, 680, (160, 175, 200)),
                       (470, 280, 460, (205, 195, 180)), (740, 340, 620, (175, 185, 205))):
        _box_building(d, x, 900 - h, w, 900, c, door=False, windows=5)
    d.rectangle((0, 900, W, H), fill=(120, 120, 128))
    d.rectangle((0, 900, W, 960), fill=(185, 185, 190))
    for x in range(30, W, 220):
        d.rectangle((x, 1500, x + 120, 1520), fill=(240, 240, 240))


def bg_home(d):
    d.rectangle((0, 0, W, 1000), fill=(245, 225, 190))
    d.rectangle((0, 1000, W, H), fill=(190, 140, 95))
    for y in range(1000, H, 90):
        d.line((0, y, W, y), fill=(170, 122, 80), width=4)
    d.rectangle((640, 260, 960, 620), fill=(160, 215, 245), outline=INK, width=LINE)
    d.line((800, 260, 800, 620), fill=INK, width=LINE)
    d.line((640, 440, 960, 440), fill=INK, width=LINE)
    d.rectangle((90, 330, 330, 520), fill=(250, 250, 250), outline=INK, width=LINE)   # family photo
    d.ellipse((150, 380, 200, 430), fill=(198, 134, 66))
    d.ellipse((220, 380, 270, 430), fill=(198, 134, 66))
    d.rectangle((560, 860, 1040, 900), fill=(150, 100, 60), outline=INK, width=LINE)  # table
    d.rectangle((590, 900, 620, 1000), fill=(150, 100, 60), outline=INK, width=4)
    d.rectangle((980, 900, 1010, 1000), fill=(150, 100, 60), outline=INK, width=4)


def bg_airport(d):
    _sky(d, (120, 185, 240), (195, 225, 250), 900)
    _cloud(d, 90, 230)
    # plane
    d.ellipse((520, 230, 980, 330), fill=(250, 250, 250), outline=INK, width=LINE)
    d.polygon([(690, 290), (800, 290), (700, 420)], fill=(220, 225, 235), outline=INK)
    d.polygon([(900, 260), (960, 160), (985, 270)], fill=(60, 120, 200), outline=INK)
    for x in range(600, 900, 45):
        d.ellipse((x, 260, x + 20, 280), fill=(120, 180, 230))
    d.rectangle((0, 620, W, 900), fill=(210, 220, 230), outline=INK, width=LINE)      # terminal
    for x in range(30, W, 130):
        d.rectangle((x, 660, x + 100, 860), fill=(150, 205, 240), outline=INK, width=4)
    d.rectangle((300, 560, 780, 630), fill=(60, 120, 200), outline=INK, width=LINE)
    d.rectangle((0, 900, W, H), fill=(170, 175, 185))


def bg_store(d):
    _sky(d, (140, 205, 245), (205, 235, 250), 800)
    d.rectangle((0, 800, W, H), fill=(200, 185, 160))
    d.rectangle((120, 330, 960, 820), fill=(240, 220, 160), outline=INK, width=LINE)
    for i, x in enumerate(range(100, 980, 110)):
        d.rectangle((x, 290, x + 110, 380), fill=(230, 70, 70) if i % 2 == 0 else (250, 250, 250), outline=INK, width=4)
    d.rectangle((220, 420, 860, 700), fill=(90, 70, 50), outline=INK, width=LINE)
    colors = [(240, 190, 60), (90, 170, 230), (230, 90, 90), (120, 200, 120)]
    for r in range(3):
        for c in range(8):
            x, y = 245 + c * 76, 440 + r * 85
            d.rectangle((x, y, x + 55, y + 65), fill=colors[(r + c) % 4], outline=INK, width=3)
    d.rectangle((220, 700, 860, 820), fill=(170, 120, 75), outline=INK, width=LINE)


def bg_office(d):
    d.rectangle((0, 0, W, 1000), fill=(225, 232, 240))
    d.rectangle((0, 1000, W, H), fill=(160, 165, 175))
    d.rectangle((80, 200, 1000, 620), fill=(165, 205, 235), outline=INK, width=LINE)
    for x in range(80, 1000, 230):
        d.line((x, 200, x, 620), fill=INK, width=LINE)
    for x, h in ((100, 250), (330, 330), (560, 210), (790, 300)):
        d.rectangle((x + 30, 620 - h, x + 150, 620), fill=(130, 150, 175))
    d.rectangle((520, 820, 1040, 870), fill=(240, 240, 240), outline=INK, width=LINE)
    d.rectangle((640, 680, 860, 820), fill=(60, 60, 70), outline=INK, width=LINE)


def bg_beach(d):
    _sky(d, (110, 190, 245), (200, 235, 250), 700)
    _sun(d, 880, 170)
    _cloud(d, 120, 200, 0.9)
    d.rectangle((0, 640, W, 900), fill=(60, 160, 210))
    for x in range(0, W, 160):
        d.arc((x, 700, x + 120, 760), 200, 340, fill=(240, 250, 255), width=6)
    d.rectangle((0, 900, W, H), fill=(245, 220, 160))
    _palm(d, 980, 960, 520)


def bg_night(d):
    _sky(d, (20, 30, 70), (60, 60, 120), 900)
    rnd = random.Random(7)
    for _ in range(60):
        x, y, r = rnd.randint(0, W), rnd.randint(0, 800), rnd.randint(2, 5)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 220))
    d.ellipse((780, 120, 960, 300), fill=(250, 245, 210))
    d.ellipse((740, 100, 900, 260), fill=(30, 40, 85))
    d.rectangle((0, 900, W, H), fill=(40, 70, 60))
    d.rectangle((80, 560, 460, 900), fill=(90, 80, 110), outline=INK, width=LINE)
    d.polygon([(50, 580), (270, 420), (490, 580)], fill=(70, 55, 85), outline=INK)
    d.rectangle((140, 640, 240, 740), fill=(255, 220, 120), outline=INK, width=4)
    d.rectangle((300, 640, 400, 740), fill=(255, 220, 120), outline=INK, width=4)


def bg_school(d):
    _sky(d, (140, 205, 245), (205, 235, 250), 800)
    _cloud(d, 760, 150)
    d.rectangle((0, 800, W, H), fill=(150, 200, 120))
    d.rectangle((90, 380, 990, 820), fill=(245, 215, 170), outline=INK, width=LINE)
    d.polygon([(60, 400), (540, 250), (1020, 400)], fill=(200, 80, 70), outline=INK)
    for x in range(140, 960, 180):
        d.rectangle((x, 460, x + 100, 560), fill=(160, 215, 245), outline=INK, width=4)
    d.rectangle((480, 660, 600, 820), fill=(140, 95, 60), outline=INK, width=LINE)
    d.line((540, 250, 540, 140), fill=INK, width=6)
    d.rectangle((540, 140, 640, 200), fill=(40, 80, 200))
    d.rectangle((540, 170, 640, 200), fill=(220, 40, 50))


def bg_market(d):
    _sky(d, (150, 205, 245), (210, 235, 250), 800)
    d.rectangle((0, 800, W, H), fill=(190, 180, 165))
    for x, c in ((20, (230, 90, 80)), (380, (90, 160, 220)), (740, (240, 190, 60))):
        d.rectangle((x, 560, x + 320, 820), fill=(200, 150, 100), outline=INK, width=LINE)
        d.polygon([(x - 20, 580), (x + 160, 440), (x + 340, 580)], fill=c, outline=INK)
        for i in range(5):
            cx = x + 40 + i * 60
            d.ellipse((cx, 620, cx + 45, 665), fill=[(230, 60, 60), (250, 160, 40), (90, 180, 70)][i % 3], outline=INK)


BG_FUNCS = {name: globals()[f"bg_{name}"] for name in BACKGROUNDS}


@lru_cache(maxsize=32)
def background(name: str) -> Image.Image:
    img = Image.new("RGB", (W, H))
    BG_FUNCS.get(name, bg_city_street)(ImageDraw.Draw(img))
    return img


# ----------------------------------------------------------------- characters
def _pick(value, options, default):
    return value if value in options else default


def character_sprite(spec: dict, expression: str = "neutral", pose: str = "stand",
                     blink: bool = False, talking: bool = False, scale: float = 1.0) -> Image.Image:
    """spec: gender, age (child/adult/old), skin, hair, hat, shirt (hex), pants (hex). Returns RGBA."""
    S = 2  # draw at 2x then downsample for smooth edges
    cw, ch = 560, 820
    img = Image.new("RGBA", (cw * S, ch * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def P(*pts):
        return [v * S for v in pts]

    def ell(cx, cy, rx, ry, fill, outline=INK, width=LINE):
        d.ellipse(P(cx - rx, cy - ry, cx + rx, cy + ry), fill=fill, outline=outline, width=width * S if outline else 0)

    def line(pts, fill=INK, width=LINE):
        d.line([v * S for p in pts for v in p], fill=fill, width=width * S, joint="curve")

    gender = _pick(spec.get("gender"), ("male", "female"), "male")
    age = _pick(spec.get("age"), ("child", "adult", "old"), "adult")
    skin = hex_rgb(SKINS.get(spec.get("skin", "medium"), SKINS["medium"]))
    hair_style = _pick(spec.get("hair"), HAIR_STYLES, "long" if gender == "female" else "short")
    hair_col = (150, 150, 155) if age == "old" else (35, 30, 30)
    hat = _pick(spec.get("hat"), HATS, "none")
    try:
        shirt = hex_rgb(spec.get("shirt") or "#A0414B")
        pants = hex_rgb(spec.get("pants") or "#2E2E3A")
    except ValueError:
        shirt, pants = (160, 65, 75), (46, 46, 58)
    expression = _pick(expression, EXPRESSIONS, "neutral")
    pose = _pick(pose, POSES, "stand")

    cx, head_y, hr = 280, 200, 125
    # long hair goes behind the head
    if hair_style == "long":
        d.rounded_rectangle(P(cx - hr - 12, head_y - 40, cx + hr + 12, head_y + 175), radius=60 * S, fill=hair_col)

    # legs and shoes
    line([(cx - 40, 560), (cx - 45, 720)], width=26)
    line([(cx + 40, 560), (cx + 45, 720)], width=26)
    ell(cx - 58, 728, 40, 20, INK, outline=None)
    ell(cx + 58, 728, 40, 20, INK, outline=None)
    # body
    body = (cx - 85, 345, cx + 85, 560)
    if gender == "female":
        d.polygon(P(cx - 80, 345, cx + 80, 345, cx + 115, 580, cx - 115, 580), fill=shirt, outline=INK, width=LINE * S)
    else:
        d.rounded_rectangle(P(*body), radius=40 * S, fill=shirt, outline=INK, width=LINE * S)
        d.rectangle(P(cx - 80, 520, cx + 80, 565), fill=pants, outline=INK, width=LINE * S)

    # arms
    sh_l, sh_r = (cx - 80, 375), (cx + 80, 375)
    arm_c = shirt
    if pose == "celebrate":
        hands = [(cx - 175, 210), (cx + 175, 210)]
    elif pose == "wave":
        hands = [(cx - 135, 530), (cx + 180, 220)]
    elif pose == "think":
        hands = [(cx - 135, 530), (cx + 40, head_y + 120)]
    else:
        hands = [(cx - 135, 530), (cx + 135, 530)]
    for sh, hand in ((sh_l, hands[0]), (sh_r, hands[1])):
        line([sh, hand], fill=INK, width=34)
        line([sh, hand], fill=arm_c, width=22)
        ell(hand[0], hand[1], 20, 20, skin)

    # neck, ears, head
    d.rectangle(P(cx - 22, head_y + hr - 20, cx + 22, 350), fill=skin)
    ell(cx - hr, head_y + 10, 22, 26, skin)
    ell(cx + hr, head_y + 10, 22, 26, skin)
    ell(cx, head_y, hr, hr, skin)

    # hair on top
    if hair_style in ("short", "long", "bun"):
        d.chord(P(cx - hr, head_y - hr, cx + hr, head_y + hr), 180, 360, fill=hair_col, outline=INK, width=LINE * S)
        d.rectangle(P(cx - hr + 4, head_y - 6, cx + hr - 4, head_y + 2), fill=skin)
        d.chord(P(cx - hr + 6, head_y - hr * 0.55, cx + hr - 6, head_y + hr * 0.55), 180, 360, fill=skin)
    if hair_style == "bun":
        ell(cx, head_y - hr - 25, 45, 40, hair_col)

    # hats
    if hat == "hard_hat":
        d.chord(P(cx - hr - 5, head_y - hr - 10, cx + hr + 5, head_y + hr - 30), 180, 360, fill=(255, 196, 30), outline=INK, width=LINE * S)
        d.rounded_rectangle(P(cx - hr - 30, head_y - 32, cx + hr + 30, head_y - 12), radius=10 * S, fill=(255, 196, 30), outline=INK, width=LINE * S)
    elif hat == "cap":
        d.chord(P(cx - hr, head_y - hr - 5, cx + hr, head_y + hr - 40), 180, 360, fill=(220, 60, 60), outline=INK, width=LINE * S)
        d.ellipse(P(cx, head_y - 45, cx + hr + 70, head_y - 15), fill=(200, 45, 45), outline=INK, width=LINE * S)
    elif hat == "bandana":
        d.chord(P(cx - hr, head_y - hr, cx + hr, head_y + hr - 50), 180, 360, fill=(220, 60, 60), outline=INK, width=LINE * S)
    elif hat == "graduation":
        d.polygon(P(cx - 170, head_y - 115, cx, head_y - 175, cx + 170, head_y - 115, cx, head_y - 60), fill=INK)
        line([(cx + 120, head_y - 115), (cx + 135, head_y - 40)], fill=(240, 190, 40), width=6)

    # face
    ey = head_y + 15
    for ex in (cx - 48, cx + 48):
        if blink:
            line([(ex - 26, ey), (ex + 26, ey)], width=7)
        else:
            ell(ex, ey, 30, 30, (255, 255, 255))
            py = ey + (6 if expression in ("sad", "crying") else 0)
            ell(ex, py, 12, 13, INK, outline=None)
            ell(ex + 4, py - 5, 4, 4, (255, 255, 255), outline=None)
    brow_y = ey - 48
    for side in (-1, 1):
        bx = cx + side * 48
        if expression in ("sad", "worried", "crying"):
            line([(bx - side * 22, brow_y), (bx + side * 22, brow_y + 12)], width=7)
        elif expression == "angry":
            line([(bx - side * 22, brow_y + 14), (bx + side * 22, brow_y - 2)], width=8)
        elif expression == "surprised":
            line([(bx - 22, brow_y - 14), (bx + 22, brow_y - 14)], width=7)
        elif expression in ("happy", "proud"):
            d.arc(P(bx - 24, brow_y - 8, bx + 24, brow_y + 18), 200, 340, fill=INK, width=7 * S)
    ell(cx - 85, ey + 50, 24, 14, (240, 140, 140), outline=None)
    ell(cx + 85, ey + 50, 24, 14, (240, 140, 140), outline=None)
    my = head_y + 85
    if talking:
        ell(cx, my, 24, 17 if expression not in ("surprised",) else 22, (120, 40, 40))
    elif expression in ("happy", "proud"):
        d.chord(P(cx - 40, my - 30, cx + 40, my + 25), 0, 180, fill=(120, 40, 40), outline=INK, width=LINE * S)
    elif expression in ("sad", "crying"):
        d.arc(P(cx - 30, my, cx + 30, my + 40), 200, 340, fill=INK, width=7 * S)
    elif expression == "surprised":
        ell(cx, my + 5, 16, 20, (120, 40, 40))
    elif expression == "angry":
        line([(cx - 28, my + 10), (cx + 28, my + 4)], width=7)
    else:
        d.arc(P(cx - 25, my - 10, cx + 25, my + 15), 20, 160, fill=INK, width=7 * S)
    if expression == "crying" and not blink:
        for ex in (cx - 48, cx + 48):
            d.polygon(P(ex - 10, ey + 38, ex + 10, ey + 38, ex, ey + 70), fill=(90, 170, 240))
    if expression == "worried":
        d.polygon(P(cx + hr - 25, head_y - 60, cx + hr - 5, head_y - 25, cx + hr - 45, head_y - 25), fill=(120, 190, 245))

    if age == "child":
        scale *= 0.72
    elif age == "old":
        scale *= 0.95
    size = (int(cw * scale), int(ch * scale))
    return img.resize(size, Image.LANCZOS)


# ----------------------------------------------------------------- text layers
def label_pill(text: str, number: str | None = None) -> Image.Image:
    text = drawable(text).upper()
    f = font(BOLD, 40)
    tw = int(f.getlength(text))
    pad, h = 34, 84
    circle = 60 if number else 0
    w = tw + pad * 2 + (circle + 16 if number else 0)
    img = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 4, w + 4, h + 4), radius=h // 2, fill=(122, 40, 40), outline=(245, 200, 80), width=4)
    x = 4 + pad
    if number:
        d.ellipse((x - 10, 16, x + circle - 10, 16 + circle - 8), fill=(245, 200, 80), outline=INK, width=3)
        nf = font(BOLD, 30)
        nw = nf.getlength(number[:2])
        d.text((x - 10 + (circle - nw) / 2, 22), number[:2], font=nf, fill=INK)
        x += circle + 6
    d.text((x, 14), text, font=f, fill=(255, 255, 255))
    return img


def big_caption(text: str) -> Image.Image:
    """Yellow text with a thick dark outline, like meme/explainer reels."""
    text = drawable(text).upper()
    fnt, lines, step = fit_text(text, BOLD, W - 160, 300, 120, 60)
    img = Image.new("RGBA", (W, len(lines) * step + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = 10
    for line in lines:
        lw = fnt.getlength(line)
        d.text(((W - lw) / 2, y), line, font=fnt, fill=(255, 205, 40), stroke_width=10, stroke_fill=(30, 25, 20))
        y += step
    return img


def subtitle_box(text: str) -> Image.Image:
    text = drawable(text)
    fnt, lines, step = fit_text(text, BOLD, W - 260, 260, 46, 32)
    widths = [fnt.getlength(l) for l in lines]
    bw = int(max(widths)) + 70
    bh = len(lines) * step + 44
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, bw, bh), fill=(110, 90, 60, 225))
    y = 20
    for line, lw in zip(lines, widths):
        d.text(((bw - lw) / 2, y), line, font=fnt, fill=(255, 255, 255))
        y += step
    return img
