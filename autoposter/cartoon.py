"""Flat cartoon story-reel artwork (backgrounds, characters, props, labels, captions), drawn with Pillow.
Style follows the Page's own reels: small round-headed characters with thick outlines, bowl haircut,
big white eyes, pink blush, white uppercase captions with yellow key words."""
from __future__ import annotations

import math
import random
import re
from functools import lru_cache

from PIL import Image, ImageDraw

from .stick import stick_sprite
from .render import BLACK, BOLD, EXTRABOLD, drawable, font, hex_rgb

W, H = 1080, 1920
HORIZON = 800          # where outdoor ground starts
FEET_Y = 1390          # where characters stand
CAPTION_Y = 1545       # centre of the running caption
INK = (34, 30, 30)
LINE = 7
YELLOW = (255, 210, 50)

BACKGROUNDS = ("grass", "block_house", "red_house", "room", "airport_departure", "airport_arrival",
               "karinderya", "saudi", "province", "city_street", "office", "sari_sari", "market",
               "school", "night", "beach", "wood", "barangay")
EXPRESSIONS = ("happy", "sad", "worried", "surprised", "neutral", "angry", "crying", "proud")
POSES = ("stand", "wave", "celebrate", "point", "think")
MOTION_POSES = ("wave2", "walk1", "walk2", "run1", "run2", "sit", "give", "give2", "work1", "work2", "count1", "count2")
ROUND_POSE = {"walk1": "stand", "walk2": "stand", "run1": "stand", "run2": "stand", "sit": "stand", "give": "point",
              "give2": "point", "work1": "wave", "work2": "stand", "count1": "stand", "count2": "think"}
PROPS = ("none", "suitcase", "phone", "box", "money")
ACTIONS = ("none", "walk_in", "walk_out", "run_in", "sit", "give", "work", "count", "jump")
HATS = ("none", "hard_hat", "cap", "helmet", "salakot", "nurse_cap", "chef_hat", "headset", "graduation")
OUTFITS = ("shirt", "polo", "uniform", "apron", "vest", "tie", "dress")
EXTRAS = ("glasses", "mustache", "beard", "earrings", "lanyard")
SKINS = {"light": "#E8B98A", "medium": "#C98A5A", "dark": "#9A6440"}
HAIR_STYLES = ("bowl", "curly", "long", "bun", "bald", "gray")


def F(weight: str, size: int):
    return font(weight, size)


def text_size(t: str, f) -> tuple[int, int]:
    b = f.getbbox(t)
    return b[2] - b[0], b[3] - b[1]


# ======================================================================= backgrounds
def _clouds(d, y=140):
    for x, yy, k in ((120, y, 1.0), (620, y + 90, 1.25), (930, y - 30, 0.8)):
        for dx, dy, r in ((0, 0, 60), (60, -25, 70), (130, 0, 58), (65, 20, 55)):
            d.ellipse((x + dx * k - r * k, yy + dy * k - r * k, x + dx * k + r * k, yy + dy * k + r * k),
                      fill=(255, 255, 255))


def _grass(d, sky=(163, 216, 244)):
    d.rectangle((0, 0, W, HORIZON), fill=sky)
    d.rectangle((0, 0, W, 260), fill=(140, 200, 240))
    _clouds(d)
    d.ellipse((-500, HORIZON - 120, 700, HORIZON + 260), fill=(128, 186, 98))
    d.ellipse((400, HORIZON - 90, 1600, HORIZON + 260), fill=(128, 186, 98))
    d.rectangle((0, HORIZON + 80, W, H), fill=(152, 201, 110))


def bg_grass(d):
    _grass(d)


def bg_block_house(d):
    _grass(d)
    x0, x1, y0, y1 = 140, 940, 330, HORIZON + 80
    d.rectangle((x0, y0, x1, y1), fill=(170, 172, 176))
    for r, y in enumerate(range(y0, y1, 52)):
        off = 0 if r % 2 == 0 else 55
        for x in range(x0 - 55 + off, x1, 110):
            d.rectangle((max(x, x0), y, min(x + 106, x1), y + 48), fill=(185, 187, 192), outline=(150, 152, 156), width=3)
    d.rectangle((x0, y0, x1, y1), outline=INK, width=LINE)
    for x in (190, 540, 890):  # unfinished rebar posts
        d.rectangle((x - 9, 180, x + 9, y0), fill=(110, 110, 115), outline=INK, width=4)
    for wx in (230, 700):
        d.rectangle((wx, 470, wx + 150, 580), fill=(185, 222, 245), outline=INK, width=LINE)
    d.rectangle((475, 610, 605, y1), fill=(150, 100, 60), outline=INK, width=LINE)


def bg_red_house(d):
    _grass(d)
    d.rectangle((230, 450, 850, HORIZON + 60), fill=(253, 236, 200), outline=INK, width=LINE)
    d.polygon([(170, 470), (540, 220), (910, 470)], fill=(214, 76, 64), outline=INK)
    d.line([(170, 470), (540, 220), (910, 470)], fill=INK, width=LINE)
    for wx in (290, 650):
        d.rectangle((wx, 540, wx + 140, 650), fill=(185, 222, 245), outline=INK, width=LINE)
    d.rectangle((475, 640, 605, HORIZON + 60), fill=(150, 100, 60), outline=INK, width=LINE)


def _window(d, x, y, w, h):
    d.rectangle((x, y, x + w, y + h), fill=(196, 228, 248), outline=INK, width=LINE)
    d.line((x + w // 2, y, x + w // 2, y + h), fill=INK, width=LINE)
    d.line((x, y + h // 2, x + w, y + h // 2), fill=INK, width=LINE)


def _perspective_floor(d, top, color, line_color, vx=540):
    d.rectangle((0, top, W, H), fill=color)
    for x in range(-1600, 2800, 230):
        d.line((vx + (x - vx) * 0.25, top, x, H), fill=line_color, width=4)


def bg_room(d):
    d.rectangle((0, 0, W, 620), fill=(252, 226, 190))
    d.rectangle((0, 620, W, 760), fill=(205, 140, 90))
    _perspective_floor(d, 760, (170, 112, 72), (140, 90, 55))
    _window(d, 880, 150, 220, 460)


def _airport(d, band_text, band_color):
    d.rectangle((0, 0, W, 740), fill=(226, 232, 240))
    _window(d, 860, 70, 230, 470)
    d.rectangle((0, 740, W, 880), fill=(84, 104, 140))
    _perspective_floor(d, 880, (190, 192, 198), (165, 167, 175))
    d.rectangle((-10, 300, W + 10, 400), fill=band_color, outline=INK, width=LINE)
    f = F(BLACK, 54)
    tw, th = text_size(band_text, f)
    d.text(((W - tw) / 2, 350 - th / 2 - 8), band_text, font=f, fill=(255, 255, 255))


def bg_airport_departure(d):
    _airport(d, "DEPARTURE", (160, 62, 62))
    for x in range(40, 520, 110):  # waiting chairs
        d.rounded_rectangle((x, 1190, x + 95, 1290), radius=14, fill=(92, 125, 190), outline=INK, width=5)


def bg_airport_arrival(d):
    _airport(d, "ARRIVAL", (62, 116, 186))


def bg_karinderya(d, name="KARINDERYA"):
    _grass(d)
    d.rectangle((180, 470, 900, HORIZON + 100), fill=(253, 236, 200), outline=INK, width=LINE)
    d.rounded_rectangle((150, 380, 930, 470), radius=10, fill=(236, 120, 40), outline=INK, width=LINE)
    for i, x in enumerate(range(160, 920, 75)):
        d.rectangle((x, 470, x + 50, 510), fill=(236, 120, 40) if i % 2 == 0 else (255, 255, 255), outline=INK, width=4)
    f = F(BLACK, 54)
    tw, th = text_size(name, f)
    d.text(((W - tw) / 2, 425 - th / 2 - 10), name, font=f, fill=(255, 255, 255))
    d.rectangle((230, 560, 850, 800), fill=(200, 160, 110), outline=INK, width=LINE)
    cols = [(230, 80, 70), (245, 200, 60), (80, 150, 220), (100, 190, 110)]
    for r in range(2):
        for c in range(7):
            x, y = 255 + c * 85, 585 + r * 105
            d.rounded_rectangle((x, y, x + 60, y + 80), radius=8, fill=cols[(r * 3 + c) % 4], outline=INK, width=4)


def bg_saudi(d):
    d.rectangle((0, 0, W, 760), fill=(150, 205, 245))
    d.ellipse((800, 60, 1020, 280), fill=(255, 214, 90))
    d.polygon([(0, 700), (300, 610), (650, 690), (1080, 600), (1080, 800), (0, 800)], fill=(232, 190, 120))
    d.rectangle((0, 780, W, H), fill=(242, 205, 145))
    for x, w, h in ((40, 200, 330), (290, 200, 400), (540, 200, 330)):
        d.rectangle((x, 780 - h, x + w, 780), fill=(222, 200, 170), outline=INK, width=LINE)
        d.rectangle((x + 65, 640, x + 135, 780), fill=(150, 105, 70), outline=INK, width=LINE)
    d.rectangle((800, 300, 870, 780), fill=(200, 205, 215), outline=INK, width=LINE)
    d.line((835, 300, 1080, 300), fill=INK, width=LINE)


def _palm(d, x, base, h=420):
    d.line((x, base, x + 30, base - h), fill=(140, 95, 55), width=34)
    top = (x + 30, base - h)
    for ang in (-160, -120, -60, -20, 200):
        a = math.radians(ang)
        d.line((top, (top[0] + 170 * math.cos(a), top[1] + 90 * math.sin(a) + 40)), fill=(60, 150, 70), width=30)


def bg_province(d):
    _grass(d)
    d.rectangle((560, 520, 930, HORIZON + 40), fill=(205, 160, 100), outline=INK, width=LINE)
    d.polygon([(520, 540), (745, 360), (970, 540)], fill=(170, 125, 70), outline=INK)
    d.rectangle((700, 640, 790, HORIZON + 40), fill=(130, 90, 55), outline=INK, width=LINE)
    _palm(d, 140, HORIZON + 60)


def bg_city_street(d):
    d.rectangle((0, 0, W, 880), fill=(163, 216, 244))
    for x, w, h, c in ((0, 260, 520, (180, 190, 210)), (250, 230, 680, (160, 175, 200)),
                       (470, 280, 460, (205, 195, 180)), (740, 340, 620, (175, 185, 205))):
        d.rectangle((x, 880 - h, x + w, 880), fill=c, outline=INK, width=LINE)
        for r in range(4):
            for cx in range(x + 30, x + w - 60, 90):
                d.rectangle((cx, 880 - h + 50 + r * 110, cx + 45, 880 - h + 110 + r * 110), fill=(196, 228, 248), outline=INK, width=4)
    _perspective_floor(d, 880, (150, 150, 158), (130, 130, 138))


def bg_office(d):
    d.rectangle((0, 0, W, 760), fill=(226, 232, 240))
    d.rectangle((80, 150, 1000, 600), fill=(165, 205, 235), outline=INK, width=LINE)
    for x in range(310, 1000, 230):
        d.line((x, 150, x, 600), fill=INK, width=LINE)
    _perspective_floor(d, 760, (175, 178, 188), (155, 158, 168))


def bg_sari_sari(d):
    bg_karinderya(d, "SARI-SARI STORE")


def bg_market(d):
    _grass(d, sky=(170, 215, 245))
    for x, c in ((20, (230, 90, 80)), (380, (90, 160, 220)), (740, (240, 190, 60))):
        d.rectangle((x, 600, x + 320, HORIZON + 60), fill=(200, 150, 100), outline=INK, width=LINE)
        d.polygon([(x - 20, 620), (x + 160, 480), (x + 340, 620)], fill=c, outline=INK)


def bg_school(d):
    _grass(d)
    d.rectangle((90, 420, 990, HORIZON + 60), fill=(245, 215, 170), outline=INK, width=LINE)
    d.polygon([(60, 440), (540, 290), (1020, 440)], fill=(200, 80, 70), outline=INK)
    for x in range(140, 960, 180):
        d.rectangle((x, 500, x + 100, 600), fill=(196, 228, 248), outline=INK, width=5)


def bg_night(d):
    d.rectangle((0, 0, W, HORIZON + 80), fill=(32, 40, 82))
    rnd = random.Random(7)
    for _ in range(60):
        x, y, r = rnd.randint(0, W), rnd.randint(0, 700), rnd.randint(2, 5)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 220))
    d.ellipse((780, 120, 960, 300), fill=(250, 245, 210))
    d.rectangle((0, HORIZON + 80, W, H), fill=(52, 82, 66))


def bg_beach(d):
    d.rectangle((0, 0, W, 700), fill=(150, 210, 245))
    d.rectangle((0, 640, W, 900), fill=(60, 160, 210))
    d.rectangle((0, 900, W, H), fill=(245, 220, 160))
    _palm(d, 980, 960, 520)


def _yero(d, x0, y0, x1, y1, color):
    """Corrugated iron roof."""
    d.polygon([(x0 - 30, y1), (x0 + 20, y0), (x1 - 20, y0), (x1 + 30, y1)], fill=color, outline=INK)
    light = tuple(min(255, c + 40) for c in color)
    for x in range(x0 - 20, x1 + 30, 22):
        d.line((x, y1 - 2, x + (x - (x0 + x1) / 2) * -0.05 + 10, y0 + 2), fill=light, width=6)
    d.line((x0 - 30, y1, x1 + 30, y1), fill=INK, width=LINE)
    for x in range(x0 + 40, x1, 140):  # rust spots and patches
        d.rectangle((x, y0 + 14, x + 34, y0 + 30), fill=(170, 95, 60))


def bg_barangay(d):
    d.rectangle((0, 0, W, HORIZON), fill=(150, 205, 240))
    d.rectangle((0, 0, W, 260), fill=(120, 185, 235))
    _clouds(d, 120)
    for x in (60, 330, 820, 1010):  # trees behind the houses
        d.ellipse((x - 120, 360, x + 120, 560), fill=(70, 150, 75))
    _palm(d, 210, HORIZON - 60, 380)
    _palm(d, 900, HORIZON - 40, 420)
    d.line((0, 420, W, 470), fill=(40, 40, 40), width=4)  # power line
    d.line((0, 440, W, 500), fill=(40, 40, 40), width=4)
    # houses
    houses = ((0, 380, (95, 150, 190), (140, 150, 160)), (380, 720, (190, 140, 90), (60, 120, 190)),
              (720, 1080, (90, 160, 200), (200, 110, 70)))
    for x0, x1, wall, roof in houses:
        top = 560
        d.rectangle((x0 + 10, top, x1 - 10, HORIZON + 60), fill=wall, outline=INK, width=LINE)
        for x in range(x0 + 30, x1 - 10, 36):  # wooden planks / ribbed walls
            d.line((x, top + 6, x, HORIZON + 54), fill=tuple(max(0, c - 25) for c in wall), width=4)
        _yero(d, x0 + 10, 470, x1 - 10, top, roof)
        dx = (x0 + x1) // 2
        d.rectangle((dx - 55, top + 90, dx + 55, HORIZON + 60), fill=(200, 60, 50), outline=INK, width=LINE)
        d.ellipse((dx + 28, top + 190, dx + 40, top + 202), fill=(240, 200, 60))
        d.rectangle((x0 + 40, top + 70, x0 + 120, top + 140), fill=(180, 140, 90), outline=INK, width=5)
    # pots with plants
    for x in (150, 560, 1000):
        d.polygon([(x - 40, HORIZON + 10), (x + 40, HORIZON + 10), (x + 30, HORIZON + 70), (x - 30, HORIZON + 70)],
                  fill=(185, 95, 55), outline=INK)
        d.ellipse((x - 50, HORIZON - 50, x + 50, HORIZON + 20), fill=(70, 160, 70), outline=INK, width=4)
    # dirt yard
    d.rectangle((0, HORIZON + 60, W, H), fill=(214, 182, 132))
    for i in range(40):
        x, y = (i * 263) % W, HORIZON + 120 + (i * 97) % (H - HORIZON - 200)
        d.ellipse((x, y, x + 14, y + 8), fill=(190, 158, 112))


def bg_wood(d):
    d.rectangle((0, 0, W, H), fill=(150, 86, 46))
    for x in range(-H, W, 95):
        d.line((x, H, x + H * 0.35, 0), fill=(128, 72, 38), width=5)


BG_FUNCS = {name: globals()[f"bg_{name}"] for name in BACKGROUNDS}


@lru_cache(maxsize=48)
def background(name: str) -> Image.Image:
    img = Image.new("RGB", (W, H))
    BG_FUNCS.get(name, bg_grass)(ImageDraw.Draw(img))
    return img


@lru_cache(maxsize=8)
def call_background(top_place: str, bottom_place: str) -> Image.Image:
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 860), fill=(226, 206, 160))
    d.rectangle((0, 860, W, H), fill=(182, 214, 238))
    d.line((0, 860, W, 860), fill=INK, width=LINE)
    f = F(BLACK, 34)
    d.text((60, 40), drawable(top_place).upper(), font=f, fill=(120, 95, 50))
    d.text((60, 900), drawable(bottom_place).upper(), font=f, fill=(50, 90, 150))
    return img


@lru_cache(maxsize=8)
def compare_background(top_label: str, bottom_label: str) -> Image.Image:
    """Split screen: wrong way on top (red), right way below (green)."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 860), fill=(250, 214, 208))
    d.rectangle((0, 860, W, H), fill=(208, 238, 206))
    for y0, y1, c in ((0, 860, (240, 190, 182)), (860, H, (184, 226, 182))):
        for x in range(-H, W, 90):  # soft diagonal stripes
            d.line((x, y1, x + (y1 - y0), y0), fill=c, width=26)
    d.line((0, 860, W, 860), fill=INK, width=LINE + 3)
    f = F(BLACK, 64)
    for (text, y, color, mark) in ((top_label or "MALI", 60, (210, 50, 45), "x"),
                                   (bottom_label or "TAMA", 920, (40, 150, 75), "check")):
        text = drawable(text).upper()
        tw, th = text_size(text, f)
        x0 = 60
        d.rounded_rectangle((x0, y, x0 + tw + 150, y + th + 50), radius=22, fill=color, outline=INK, width=6)
        cx0, cy0 = x0 + 55, y + (th + 50) // 2
        if mark == "x":
            d.line((cx0 - 22, cy0 - 22, cx0 + 22, cy0 + 22), fill=(255, 255, 255), width=12)
            d.line((cx0 - 22, cy0 + 22, cx0 + 22, cy0 - 22), fill=(255, 255, 255), width=12)
        else:
            d.line((cx0 - 24, cy0, cx0 - 6, cy0 + 20, cx0 + 26, cy0 - 22), fill=(255, 255, 255), width=12, joint="curve")
        d.text((x0 + 105, y + 14), text, font=f, fill=(255, 255, 255))
    return img


# ======================================================================= characters
def _pick(value, options, default):
    return value if value in options else default


def action_cycle(action: str, pose: str, prop: str) -> dict:
    """Poses an action loops through (every n frames); 'rest' is the pose when the move is over."""
    base = "phone" if prop == "phone" else pose
    if pose == "wave" and prop != "phone" and action in ("none", "jump"):
        return {"poses": ["wave", "wave2"], "every": 6}
    if action in ("walk_in", "walk_out"):
        return {"poses": ["walk1", "walk2"], "every": 5, "rest": [base]}
    if action == "run_in":
        return {"poses": ["run1", "run2"], "every": 3, "rest": [base]}
    if action == "sit":
        return {"poses": ["sit"], "every": 8}
    if action == "give":
        return {"poses": ["give", "give2"], "every": 9}
    if action == "work":
        return {"poses": ["work1", "work2"], "every": 6}
    if action == "count":
        return {"poses": ["count1", "count2"], "every": 7}
    return {"poses": [base], "every": 8}


def bench(scale: float = 1.0) -> Image.Image:
    """Wooden bench drawn behind a sitting character."""
    w, h = int(300 * scale), int(150 * scale)
    img = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lw = max(3, int(6 * scale))
    d.rectangle((4, 4, w + 4, int(40 * scale)), fill=(160, 110, 65), outline=INK, width=lw)
    for x in (int(24 * scale), w - int(24 * scale)):
        d.rectangle((x - int(10 * scale), int(40 * scale), x + int(10 * scale), h), fill=(130, 85, 50), outline=INK,
                    width=lw)
    return img


def character_sprite(spec: dict, expression: str = "neutral", pose: str = "stand", prop: str = "none",
                     blink: bool = False, talking: bool = False, scale: float = 1.0) -> Image.Image:
    """spec keys: gender, age (child/adult/old), skin, hair, hat, shirt (hex). Returns an RGBA sprite
    whose bottom edge is the soles of the feet."""
    S = 2
    cw, ch = 520, 700
    img = Image.new("RGBA", (cw * S, ch * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def P(*v):
        return [x * S for x in v]

    def ell(cx, cy, rx, ry, fill, outline=INK, width=LINE):
        d.ellipse(P(cx - rx, cy - ry, cx + rx, cy + ry), fill=fill, outline=outline if outline else None,
                  width=width * S if outline else 0)

    def line(pts, fill=INK, width=LINE):
        d.line([v * S for p in pts for v in p], fill=fill, width=width * S, joint="curve")

    gender = _pick(spec.get("gender"), ("male", "female"), "male")
    age = _pick(spec.get("age"), ("child", "adult", "old"), "adult")
    skin = hex_rgb(SKINS.get(spec.get("skin"), SKINS["medium"]))
    hair = _pick(spec.get("hair"), HAIR_STYLES, "long" if gender == "female" else "bowl")
    if age == "old" and hair not in ("bald",):
        hair = "gray" if hair in ("bowl", "curly") else hair
    hair_col = (165, 165, 170) if (age == "old" or hair == "gray") else (38, 34, 34)
    hat = _pick(spec.get("hat"), HATS, "none")
    try:
        shirt = hex_rgb(spec.get("shirt") or "#4A78B5")
    except ValueError:
        shirt = (74, 120, 181)
    pants = (52, 52, 64)
    expression = _pick(expression, EXPRESSIONS, "neutral")
    raw_pose = pose if pose in POSES + MOTION_POSES else "stand"
    pose = "phone" if prop == "phone" else ROUND_POSE.get(raw_pose, raw_pose)
    outfit = _pick(spec.get("outfit"), OUTFITS, "shirt")
    extras = {e for e in (spec.get("extras") or []) if e in EXTRAS}
    if spec.get("style", "stick") == "stick":
        return stick_sprite(spec, expression, raw_pose, prop, blink, talking, scale, skin=skin, hair=hair,
                            hair_col=hair_col, hat=hat, shirt=shirt, outfit=outfit, extras=extras,
                            gender=gender, age=age)

    cx, hy, hr = 260, 180, 160
    if hair in ("long", "bun") or (gender == "female" and hair == "gray"):
        d.rounded_rectangle(P(cx - hr - 22, hy - 60, cx + hr + 22, hy + 150), radius=90 * S, fill=hair_col,
                            outline=INK, width=LINE * S)

    # legs + feet
    for sx in (-34, 34):
        line([(cx + sx, 480), (cx + sx, 600)], width=20)
        ell(cx + sx * 1.35, 610, 40, 19, INK, outline=None)
    # shirt / dress + pants band
    if outfit == "dress":
        d.polygon(P(cx - 70, 335, cx + 70, 335, cx + 120, 520, cx - 120, 520), fill=shirt, outline=INK, width=LINE * S)
        d.line(P(cx - 70, 335, cx + 70, 335), fill=INK, width=LINE * S)
    elif gender == "female":
        d.rounded_rectangle(P(cx - 80, 330, cx + 80, 490), radius=26 * S, fill=shirt, outline=INK, width=LINE * S)
    else:
        d.rounded_rectangle(P(cx - 80, 330, cx + 80, 470), radius=30 * S, fill=shirt, outline=INK, width=LINE * S)
        d.rounded_rectangle(P(cx - 76, 452, cx + 76, 492), radius=12 * S, fill=pants, outline=INK, width=LINE * S)
    light = tuple(min(255, c + 70) for c in shirt)
    if outfit in ("polo", "tie", "uniform"):
        d.polygon(P(cx - 34, 332, cx, 362, cx - 8, 380, cx - 44, 346), fill=(250, 250, 250), outline=INK)
        d.polygon(P(cx + 34, 332, cx, 362, cx + 8, 380, cx + 44, 346), fill=(250, 250, 250), outline=INK)
    if outfit == "tie":
        d.polygon(P(cx - 10, 362, cx + 10, 362, cx + 16, 430, cx, 448, cx - 16, 430), fill=(200, 45, 50), outline=INK)
    if outfit == "uniform":
        d.rectangle(P(cx + 22, 385, cx + 60, 420), outline=INK, width=4 * S)
        ell(cx - 40, 395, 12, 12, (245, 200, 60))
    if outfit == "apron":
        d.rounded_rectangle(P(cx - 62, 370, cx + 62, 500), radius=14 * S, fill=(250, 246, 235), outline=INK, width=5 * S)
        d.rectangle(P(cx - 30, 430, cx + 30, 465), outline=INK, width=4 * S)
    if outfit == "vest":
        for y in (390, 430):
            d.rectangle(P(cx - 78, y, cx + 78, y + 14), fill=(250, 220, 60), outline=INK, width=3 * S)
    if "lanyard" in extras:
        d.line(P(cx - 30, 334, cx, 400, cx + 30, 334), fill=(60, 110, 200), width=5 * S)
        d.rounded_rectangle(P(cx - 20, 398, cx + 20, 446), radius=4 * S, fill=(255, 255, 255), outline=INK, width=4 * S)
    _ = light

    # arms
    shoulders = ((cx - 72, 360), (cx + 72, 360))
    hands = {"stand": ((cx - 120, 460), (cx + 120, 460)),
             "wave": ((cx - 120, 460), (cx + 175, 250)),
             "wave2": ((cx - 120, 460), (cx + 205, 300)),
             "celebrate": ((cx - 210, 380), (cx + 210, 380)),
             "point": ((cx - 120, 460), (cx + 230, 370)),
             "think": ((cx - 120, 460), (cx + 40, 300)),
             "phone": ((cx - 120, 460), (cx + 150, 215))}[pose]
    if prop == "box":
        hands = (hands[0], (cx + 150, 410))
    for sh, hand in zip(shoulders, hands):
        line([sh, hand], fill=INK, width=30)
        line([sh, hand], fill=shirt, width=17)
        ell(hand[0], hand[1], 17, 17, skin)

    # head
    for sx in (-1, 1):
        ell(cx + sx * hr, hy + 25, 26, 30, skin)
    ell(cx, hy, hr, hr, skin)
    # hair on top of head (clipped to head circle)
    if hair != "bald":
        mask = Image.new("L", img.size, 0)
        md = ImageDraw.Draw(mask)
        md.ellipse(P(cx - hr, hy - hr, cx + hr, hy + hr), fill=255)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        cut = hy - 5 if hair in ("bowl", "gray", "curly") else hy - 40
        ld.rectangle(P(0, 0, cw, cut), fill=hair_col + (255,))
        if hair in ("bowl", "gray"):
            ld.rectangle(P(0, cut - 26, cw, cut), fill=(18, 16, 16, 255) if hair == "bowl" else (140, 140, 145, 255))
        if hair in ("long", "bun"):
            ld.pieslice(P(cx - hr - 40, hy - hr - 40, cx + 30, hy + 40), 180, 270, fill=hair_col + (255,))
        img.paste(layer, (0, 0), Image.composite(layer, Image.new("RGBA", img.size), mask).split()[3])
        d.ellipse(P(cx - hr, hy - hr, cx + hr, hy + hr), outline=INK, width=LINE * S)
        if hair == "curly":
            for a in range(180, 361, 18):
                r = math.radians(a)
                ell(cx + hr * math.cos(r), hy + hr * math.sin(r), 30, 30, hair_col)
        if hair == "bun":
            ell(cx, hy - hr - 20, 48, 42, hair_col)
        if gender == "female":
            ell(cx + 95, hy - 110, 16, 12, (240, 110, 150))
    else:
        d.ellipse(P(cx - hr, hy - hr, cx + hr, hy + hr), outline=INK, width=LINE * S)
    if hat == "hard_hat":
        d.chord(P(cx - hr - 6, hy - hr - 14, cx + hr + 6, hy + hr - 40), 180, 360, fill=(255, 196, 30), outline=INK, width=LINE * S)
        d.rounded_rectangle(P(cx - hr - 34, hy - 44, cx + hr + 34, hy - 20), radius=10 * S, fill=(255, 196, 30), outline=INK, width=LINE * S)
    elif hat == "cap":
        d.chord(P(cx - hr, hy - hr - 6, cx + hr, hy + hr - 50), 180, 360, fill=(214, 64, 60), outline=INK, width=LINE * S)
        d.rounded_rectangle(P(cx - 20, hy - 52, cx + hr + 70, hy - 28), radius=10 * S, fill=(190, 50, 50), outline=INK, width=LINE * S)
    elif hat == "helmet":  # motorcycle helmet with visor (riders)
        d.chord(P(cx - hr - 18, hy - hr - 22, cx + hr + 18, hy + hr + 10), 170, 370, fill=(40, 120, 200), outline=INK, width=LINE * S)
        d.rounded_rectangle(P(cx - hr + 16, hy - 78, cx + hr - 16, hy - 50), radius=12 * S, fill=(30, 40, 60), outline=INK, width=5 * S)
        d.line(P(cx - 40, hy - hr - 10, cx + 40, hy - hr - 10), fill=(250, 250, 250), width=8 * S)
    elif hat == "salakot":  # farmer's hat
        d.polygon(P(cx - hr - 70, hy - 30, cx, hy - hr - 110, cx + hr + 70, hy - 30), fill=(222, 184, 110), outline=INK)
        d.line(P(cx - hr - 70, hy - 30, cx, hy - hr - 110, cx + hr + 70, hy - 30, cx - hr - 70, hy - 30), fill=INK, width=LINE * S)
        for k in range(-2, 3):
            d.line(P(cx, hy - hr - 105, cx + k * 70, hy - 34), fill=(180, 140, 75), width=3 * S)
    elif hat == "nurse_cap":
        d.polygon(P(cx - 70, hy - hr + 10, cx + 70, hy - hr + 10, cx + 55, hy - hr - 40, cx - 55, hy - hr - 40), fill=(255, 255, 255), outline=INK)
        d.rectangle(P(cx - 10, hy - hr - 30, cx + 10, hy - hr), fill=(220, 50, 50))
        d.rectangle(P(cx - 20, hy - hr - 20, cx + 20, hy - hr - 10), fill=(220, 50, 50))
    elif hat == "chef_hat":
        d.rounded_rectangle(P(cx - 90, hy - hr - 20, cx + 90, hy - hr + 40), radius=8 * S, fill=(255, 255, 255), outline=INK, width=5 * S)
        for dx in (-60, 0, 60):
            ell(cx + dx, hy - hr - 50, 52, 46, (255, 255, 255), width=5)
    elif hat == "headset":  # call center
        d.arc(P(cx - hr - 12, hy - hr - 12, cx + hr + 12, hy + hr), 190, 350, fill=(40, 40, 48), width=14 * S)
        ell(cx - hr - 6, hy + 20, 26, 36, (40, 40, 48))
        ell(cx + hr + 6, hy + 20, 26, 36, (40, 40, 48))
        d.line(P(cx - hr - 6, hy + 40, cx - 70, hy + 120), fill=(40, 40, 48), width=7 * S)
        ell(cx - 66, hy + 120, 10, 10, (40, 40, 48), outline=None)
    elif hat == "graduation":
        d.polygon(P(cx - 175, hy - hr + 20, cx, hy - hr - 40, cx + 175, hy - hr + 20, cx, hy - hr + 70), fill=INK)
        d.line(P(cx + 120, hy - hr + 20, cx + 140, hy - hr + 100), fill=(240, 190, 40), width=7 * S)

    # face
    ey = hy + 35
    happy_eyes = expression in ("happy", "proud") and not talking
    for sx in (-58, 58):
        ex = cx + sx
        if blink:
            line([(ex - 28, ey), (ex + 28, ey)], width=7)
        elif happy_eyes:
            d.arc(P(ex - 28, ey - 18, ex + 28, ey + 30), 200, 340, fill=INK, width=8 * S)
        else:
            ell(ex, ey, 36, 36, (255, 255, 255))
            py = ey + (6 if expression in ("sad", "crying") else 0)
            ell(ex, py, 16, 17, INK, outline=None)
            ell(ex + 6, py - 6, 5, 5, (255, 255, 255), outline=None)
    by = ey - 52
    brow = (95, 80, 75) if hair in ("bowl", "curly", "gray") else INK
    for side in (-1, 1):
        bx = cx + side * 58
        if expression in ("sad", "worried", "crying"):
            line([(bx - side * 26, by), (bx + side * 24, by + 12)], fill=brow, width=7)
        elif expression == "angry":
            line([(bx - side * 26, by + 14), (bx + side * 24, by - 4)], fill=brow, width=9)
        elif expression == "surprised":
            line([(bx - 24, by - 10), (bx + 24, by - 10)], fill=brow, width=7)
        else:
            line([(bx - 24, by + 2), (bx + 24, by + 2)], fill=brow, width=6)
    for sx in (-100, 100):
        ell(cx + sx, ey + 52, 26, 18, (240, 140, 150), outline=None)
    my = hy + 112
    if talking:
        ell(cx, my, 22, 16, (150, 40, 50))
    elif expression in ("happy", "proud"):
        d.chord(P(cx - 36, my - 26, cx + 36, my + 24), 0, 180, fill=(150, 40, 50), outline=INK, width=6 * S)
    elif expression in ("sad", "crying", "worried"):
        d.arc(P(cx - 24, my - 4, cx + 24, my + 30), 200, 340, fill=INK, width=7 * S)
    elif expression == "surprised":
        ell(cx, my + 4, 15, 19, (150, 40, 50))
    elif expression == "angry":
        line([(cx - 24, my + 8), (cx + 24, my + 2)], width=7)
    else:
        d.arc(P(cx - 20, my - 12, cx + 20, my + 12), 20, 160, fill=INK, width=7 * S)
    if "mustache" in extras:
        d.chord(P(cx - 46, my - 34, cx - 2, my - 4), 180, 360, fill=hair_col)
        d.chord(P(cx + 2, my - 34, cx + 46, my - 4), 180, 360, fill=hair_col)
    if "beard" in extras:
        d.arc(P(cx - hr + 20, hy - 20, cx + hr - 20, hy + hr + 6), 25, 155, fill=hair_col, width=22 * S)
    if "glasses" in extras:
        for sx in (-58, 58):
            d.ellipse(P(cx + sx - 44, ey - 44, cx + sx + 44, ey + 44), outline=INK, width=7 * S)
        d.line(P(cx - 14, ey - 6, cx + 14, ey - 6), fill=INK, width=6 * S)
    if "earrings" in extras:
        for sx in (-1, 1):
            ell(cx + sx * hr, hy + 62, 9, 9, (245, 200, 60), width=3)
    if expression == "crying" and not blink:
        for sx in (-58, 58):
            d.polygon(P(cx + sx - 11, ey + 45, cx + sx + 11, ey + 45, cx + sx, ey + 80), fill=(90, 170, 240))
    if expression == "worried":
        d.polygon(P(cx + hr - 18, hy - 40, cx + hr + 2, hy - 2, cx + hr - 38, hy - 2), fill=(130, 195, 245), outline=INK)

    # props
    if prop == "phone":
        d.rounded_rectangle(P(cx + 138, 150, cx + 172, 235), radius=8 * S, fill=(80, 150, 230), outline=INK, width=5 * S)
        ell(hands[1][0], hands[1][1], 17, 17, skin)
    elif prop == "box":
        d.rounded_rectangle(P(cx + 140, 370, cx + 250, 450), radius=8 * S, fill=(130, 82, 50), outline=INK, width=LINE * S)
        d.rectangle(P(cx + 140, 370, cx + 250, 392), fill=(105, 64, 38), outline=INK, width=4 * S)
    elif prop == "money":
        d.rounded_rectangle(P(hands[1][0] - 10, hands[1][1] - 40, hands[1][0] + 80, hands[1][1] + 5), radius=6 * S,
                            fill=(120, 200, 120), outline=INK, width=5 * S)
        ell(hands[1][0] + 35, hands[1][1] - 18, 12, 12, (90, 170, 90), outline=None)

    if age == "child":
        scale *= 0.72
    elif age == "old":
        scale *= 0.96
    out = img.resize((int(cw * scale), int(ch * scale)), Image.LANCZOS)
    bbox = out.getbbox()
    if bbox:
        out = out.crop((0, 0, out.width, bbox[3]))
    k = out.width / cw  # where the head is, for emotion effects
    out.info["head"] = (cx * k, hy * k, hr * k)
    return out


def suitcase(scale: float = 1.0) -> Image.Image:
    S = 2
    img = Image.new("RGBA", (140 * S, 200 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40 * S, 8 * S, 100 * S, 50 * S), radius=10 * S, outline=INK, width=8 * S)
    d.rounded_rectangle((10 * S, 40 * S, 130 * S, 180 * S), radius=14 * S, fill=(52, 92, 170), outline=INK, width=7 * S)
    for x in (30, 110):
        d.ellipse(((x - 10) * S, 178 * S, (x + 10) * S, 198 * S), fill=INK)
    return img.resize((int(140 * scale), int(200 * scale)), Image.LANCZOS)


# ======================================================================= labels & text
def pill(text: str, icon: str = "!", color=(122, 34, 40)) -> Image.Image:
    text = drawable(text).upper()
    f = F(EXTRABOLD, 40)
    tw, _ = text_size(text, f)
    h, circ = 86, 52
    w = tw + 60 + circ + 16
    img = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 4, w + 4, h + 4), radius=h // 2, fill=color, outline=(240, 196, 80), width=4)
    d.ellipse((26, 4 + (h - circ) // 2, 26 + circ, 4 + (h + circ) // 2), fill=(245, 200, 70), outline=INK, width=3)
    fi = F(BLACK, 32)
    iw, ih = text_size(icon[:1], fi)
    d.text((26 + (circ - iw) / 2, 4 + h / 2 - ih / 2 - 8), icon[:1], font=fi, fill=INK)
    d.text((26 + circ + 16, 4 + h / 2 - 26), text, font=f, fill=(255, 255, 255))
    return img


def sign(text: str, style: str = "red", size: int = 44) -> Image.Image:
    text = drawable(text).upper()
    if style == "stamp":
        f = F(BLACK, 76)
        tw, th = text_size(text, f)
        img = Image.new("RGBA", (tw + 90, th + 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rectangle((6, 6, tw + 84, th + 74), fill=(255, 250, 245), outline=(205, 52, 52), width=9)
        d.text((45, 22), text, font=f, fill=(205, 52, 52))
        return img.rotate(-7, expand=True, resample=Image.BICUBIC)
    if style == "banner":
        f = F(BLACK, 52)
        tw, th = text_size(text, f)
        img = Image.new("RGBA", (tw + 80, th + 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rectangle((4, 4, tw + 76, th + 56), fill=(255, 255, 255), outline=(205, 52, 52), width=6)
        d.text((40, 18), text, font=f, fill=(205, 52, 52))
        return img
    colors = {"red": (210, 58, 58), "green": (40, 140, 80), "blue": (62, 110, 190)}
    f = F(EXTRABOLD, size)
    tw, th = text_size(text, f)
    img = Image.new("RGBA", (tw + 70, th + 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((3, 3, tw + 67, th + 47), radius=14, fill=colors.get(style, colors["red"]), outline=INK, width=5)
    d.text((35, 14), text, font=f, fill=(255, 255, 255))
    return img


def bubble(text: str, tail_right: bool = False) -> Image.Image:
    text = drawable(text).upper()
    f = F(EXTRABOLD, 36)
    words, lines, cur = text.split(), [], ""
    for wd in words:
        trial = f"{cur} {wd}".strip()
        if f.getlength(trial) > 620 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    lines.append(cur)
    lw = max(int(f.getlength(l)) for l in lines)
    bw, bh = lw + 80, len(lines) * 48 + 46
    img = Image.new("RGBA", (bw + 10, bh + 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tx = bw - 110 if tail_right else 90
    d.polygon([(tx, bh - 6), (tx + 46, bh - 6), (tx + (40 if tail_right else 6), bh + 42)], fill=(255, 255, 255), outline=INK)
    d.line([(tx, bh), (tx + (40 if tail_right else 6), bh + 42), (tx + 46, bh)], fill=INK, width=6)
    d.rounded_rectangle((4, 4, bw, bh), radius=36, fill=(255, 255, 255), outline=INK, width=6)
    d.rectangle((tx + 6, bh - 8, tx + 40, bh - 1), fill=(255, 255, 255))
    y = 26
    for l in lines:
        d.text(((bw - f.getlength(l)) / 2 + 2, y), l, font=f, fill=INK)
        y += 48
    return img


def _norm(word: str) -> str:
    return re.sub(r"[^\w₱%]", "", word.lower())


def caption(words: list[str], highlight: set[str]) -> Image.Image:
    """White uppercase words with a black outline; highlighted words in yellow."""
    size = 80
    while True:
        f = F(BLACK, size)
        space = f.getlength(" ")
        widths = [f.getlength(drawable(w).upper()) for w in words]
        total = sum(widths) + space * (len(words) - 1)
        if total <= W - 80 or size <= 44:
            break
        size -= 4
    img = Image.new("RGBA", (W, size + 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = (W - total) / 2
    for w, ww in zip(words, widths):
        color = YELLOW if _norm(w) in highlight else (255, 255, 255)
        d.text((x, 18), drawable(w).upper(), font=f, fill=color, stroke_width=9, stroke_fill=INK)
        x += ww + space
    return img


def rule_badge(number: int | str, title: str = "", label: str = "RULE") -> Image.Image:
    f = F(BLACK, 58)
    t = f"{drawable(label).upper() or 'RULE'} #{number}"
    tw, th = text_size(t, f)
    sub = sign(title, "blue") if title else None
    w = max(tw + 70, sub.width if sub else 0)
    h = th + 50 + (sub.height + 24 if sub else 0)
    img = Image.new("RGBA", (w + 6, h + 6), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0 = (w - tw - 70) // 2
    d.rounded_rectangle((x0 + 3, 3, x0 + tw + 73, th + 53), radius=14, fill=(40, 140, 80), outline=INK, width=6)
    d.text((x0 + 38, 12), t, font=f, fill=(255, 255, 255))
    if sub:
        img.paste(sub, ((w - sub.width) // 2, th + 74), sub)
    return img


def jar(fill: float, label: str = "IPON") -> Image.Image:
    S = 2
    jw, jh = 330, 460
    img = Image.new("RGBA", (jw * S, jh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((70 * S, 10 * S, 260 * S, 70 * S), radius=10 * S, fill=(150, 100, 60), outline=INK, width=7 * S)
    d.rounded_rectangle((20 * S, 60 * S, 310 * S, 450 * S), radius=50 * S, fill=(235, 245, 252), outline=INK, width=8 * S)
    fill = max(0.0, min(1.0, fill))
    top = 440 - int(360 * fill)
    if fill > 0.02:
        d.rounded_rectangle((30 * S, top * S, 300 * S, 440 * S), radius=40 * S, fill=(246, 200, 60))
    d.rounded_rectangle((20 * S, 60 * S, 310 * S, 450 * S), radius=50 * S, outline=INK, width=8 * S)
    f = F(BLACK, 52 * S)
    t = drawable(label).upper()[:10]
    tw, th = text_size(t, f)
    d.rounded_rectangle((165 * S - tw / 2 - 26 * S, 220 * S, 165 * S + tw / 2 + 26 * S, 300 * S), radius=12 * S,
                        fill=(246, 230, 170), outline=INK, width=5 * S)
    d.text((165 * S - tw / 2, 232 * S), t, font=f, fill=(120, 80, 30))
    return img.resize((int(jw * 1.45), int(jh * 1.45)), Image.LANCZOS)


def budget_list(title: str, items: list[dict], shown: int) -> Image.Image:
    w, row = 900, 125
    h = 170 + max(5, len(items)) * row
    img = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((14, 14, w + 14, h + 14), radius=24, fill=(60, 35, 20, 160))
    d.rounded_rectangle((2, 2, w, h), radius=24, fill=(252, 246, 232), outline=INK, width=6)
    ft = F(EXTRABOLD, 40)
    t = drawable(title).upper()
    d.text(((w - ft.getlength(t)) / 2, 40), t, font=ft, fill=(60, 50, 45))
    fi = F(EXTRABOLD, 50)
    y = 145
    for it in items[:shown]:
        label = drawable(str(it.get("label", ""))).upper()
        amount = drawable(str(it.get("amount", "")))
        total = it.get("total")
        color = (40, 140, 80) if total else INK
        if total:
            d.line((50, y - 18, w - 50, y - 18), fill=INK, width=5)
        size = 50
        while F(EXTRABOLD, size).getlength(label) + fi.getlength(amount) > w - 160 and size > 30:
            size -= 4
        d.text((60, y + (50 - size) // 2), label[:28], font=F(EXTRABOLD, size), fill=color)
        d.text((w - 60 - fi.getlength(amount), y), amount, font=fi, fill=color)
        y += row
    return img


def stop_sign(text: str = "HINDI") -> Image.Image:
    S = 2
    r = 190
    img = Image.new("RGBA", (2 * r * S + 20, 2 * r * S + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((10, 10, 2 * r * S + 10, 2 * r * S + 10), fill=(220, 50, 50), outline=INK, width=8 * S)
    d.ellipse((40 * S, 40 * S, (2 * r - 30) * S, (2 * r - 30) * S), outline=(255, 255, 255), width=14 * S)
    t = drawable(text).upper()[:8]
    size = 110 * S
    while F(BLACK, size).getlength(t) > 280 * S:
        size -= 8
    f = F(BLACK, size)
    tw, th = text_size(t, f)
    d.text((r * S + 10 - tw / 2, r * S + 10 - th / 2 - size * 0.22), t, font=f, fill=(255, 255, 255))
    return img.resize((2 * r + 10, 2 * r + 10), Image.LANCZOS)


def big_number(text: str) -> Image.Image:
    t = drawable(text).upper()
    size = 150
    while F(BLACK, size).getlength(t) > W - 120 and size > 60:
        size -= 8
    f = F(BLACK, size)
    img = Image.new("RGBA", (W, size + 70), (0, 0, 0, 0))
    ImageDraw.Draw(img).text(((W - f.getlength(t)) / 2, 20), t, font=f, fill=YELLOW, stroke_width=12, stroke_fill=INK)
    return img


def share_pills() -> Image.Image:
    a, b = sign("I-SHARE", "green", 54), sign("I-FOLLOW", "red", 54)
    img = Image.new("RGBA", (a.width + b.width + 24, max(a.height, b.height)), (0, 0, 0, 0))
    img.paste(a, (0, 0), a)
    img.paste(b, (a.width + 24, 0), b)
    return img


# ------------------------------------------------------------------ animated emotion effects
def emotion_fx(img: Image.Image, expression: str, pose: str, head: tuple[float, float, float], t: float) -> None:
    """Draw a small looping effect around a character's head (x, y, radius in frame pixels) at time t."""
    hx, hy, r = head
    d = ImageDraw.Draw(img, "RGBA")
    if pose == "celebrate":  # keep it clean: sparkles only for a real win
        for i, (ax, ay) in enumerate(((-1.25, -0.9), (1.3, -0.7))):
            k = 0.5 + 0.5 * math.sin(t * 6 + i * 1.7)
            if k < 0.15:
                continue
            x, y, s = hx + ax * r, hy + ay * r, r * 0.12 * k
            pts = [(x, y - s * 2), (x + s * 0.5, y - s * 0.5), (x + s * 2, y), (x + s * 0.5, y + s * 0.5),
                   (x, y + s * 2), (x - s * 0.5, y + s * 0.5), (x - s * 2, y), (x - s * 0.5, y - s * 0.5)]
            d.polygon(pts, fill=(255, 214, 40, 255), outline=(40, 30, 20, 255))
    if expression in ("sad", "crying"):
        for i, sx in enumerate((-0.36, 0.36)):
            p = (t * 0.9 + i * 0.5) % 1.0
            x, y, s = hx + sx * r, hy + r * (0.35 + p * 0.9), r * 0.07
            a = int(255 * (1 - p))
            d.ellipse((x - s, y - s, x + s, y + s), fill=(90, 170, 240, a))
            d.polygon([(x - s, y), (x, y - s * 2.4), (x + s, y)], fill=(90, 170, 240, a))
    if expression == "worried":
        p = (t * 0.7) % 1.0
        x, y, s = hx + r * 0.95, hy - r * 0.55 + p * r * 0.6, r * 0.1
        d.ellipse((x - s, y - s, x + s, y + s), fill=(150, 210, 255, 240), outline=(40, 30, 20, 255), width=3)
        d.polygon([(x - s * 0.9, y - s * 0.3), (x, y - s * 2.3), (x + s * 0.9, y - s * 0.3)], fill=(150, 210, 255, 240))
    if expression == "angry":
        x, y, s = hx + r * 0.85, hy - r * 0.85, r * (0.16 + 0.03 * math.sin(t * 10))
        for ang in (45, 135, 225, 315):
            dx, dy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            d.line((x + dx * s * 0.4, y + dy * s * 0.4, x + dx * s * 1.4, y + dy * s * 1.4), fill=(220, 40, 40, 255),
                   width=max(3, int(r * 0.06)))
    if expression == "surprised" or pose == "think":
        mark = "!" if expression == "surprised" else "?"
        size = int(r * (0.62 + 0.06 * math.sin(t * 8)))
        f = font(BLACK, max(12, size))
        x, y = hx + r * 0.95, hy - r * 1.3
        d.text((x, y), mark, font=f, fill=(255, 214, 40, 255) if mark == "!" else (255, 255, 255, 255),
               stroke_width=max(3, size // 10), stroke_fill=(40, 30, 20, 255), anchor="mm")
