"""Barangay-style cartoon people: tall oval heads with a big nose, small eyes, thin black stick arms and legs,
simple clothes and hats. Same options as the round-head style in cartoon.py."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

INK = (28, 24, 24)
LINE = 6


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def stick_sprite(spec: dict, expression: str, pose: str, prop: str, blink: bool, talking: bool, scale: float,
                 *, skin, hair, hair_col, hat, shirt, outfit, extras, gender, age) -> Image.Image:
    S = 2
    cw, ch = 440, 700
    img = Image.new("RGBA", (cw * S, ch * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def P(*v):
        return [x * S for x in v]

    def ell(x, y, rx, ry, fill, outline=INK, width=LINE):
        d.ellipse(P(x - rx, y - ry, x + rx, y + ry), fill=fill, outline=outline if outline else None,
                  width=width * S if outline else 0)

    def line(pts, fill=INK, width=9):
        d.line([v * S for p in pts for v in p], fill=fill, width=width * S, joint="curve")

    cx = 220
    hy, rx, ry = 165, 80, 102         # oval head
    neck_y = hy + ry - 6
    top, hip = neck_y + 22, 420       # shirt from top to hip
    pants = (60, 70, 96) if outfit not in ("dress",) else None
    dark = _shade(shirt, 0.78)

    # legs + slippers
    legs = {  # (knee, foot) for left and right leg
        "walk1": (((cx - 30, 505), (cx - 26, 572)), (None, (cx + 24, 600))),
        "walk2": ((None, (cx - 24, 600)), ((cx + 30, 505), (cx + 26, 572))),
        "run1": (((cx - 44, 470), (cx - 56, 535)), (None, (cx + 40, 600))),
        "run2": ((None, (cx - 40, 600)), ((cx + 44, 470), (cx + 56, 535))),
        "sit": (((cx - 50, 470), (cx - 46, 600)), ((cx + 50, 470), (cx + 46, 600))),
    }.get(pose, ((None, (cx - 21, 600)), (None, (cx + 21, 600))))
    for sx, (knee, foot) in zip((-16, 16), legs):
        pts = [(cx + sx, hip - 10)] + ([knee] if knee else []) + [foot]
        line(pts, width=9)
        ell(foot[0] + sx * 0.9, foot[1] + 6, 26, 10, (70, 60, 55), outline=INK, width=4)
    # shorts / skirt
    if outfit == "dress":
        d.polygon(P(cx - 50, top + 10, cx + 50, top + 10, cx + 82, hip + 50, cx - 82, hip + 50), fill=shirt,
                  outline=INK, width=LINE * S)
    else:
        d.rounded_rectangle(P(cx - 50, hip - 26, cx + 50, hip + 34), radius=8 * S, fill=pants, outline=INK,
                            width=LINE * S)
        d.line(P(cx, hip, cx, hip + 32), fill=INK, width=4 * S)

    # torso (slightly wider at the bottom)
    if outfit != "dress":
        d.polygon(P(cx - 46, top, cx + 46, top, cx + 56, hip, cx - 56, hip), fill=shirt, outline=INK, width=LINE * S)
    d.polygon(P(cx + 18, top + 4, cx + 44, top + 4, cx + 52, hip - 4, cx + 26, hip - 4), fill=dark)  # shading
    if outfit != "dress":
        d.line(P(cx + 46, top, cx + 56, hip), fill=INK, width=LINE * S)
    else:
        d.line(P(cx + 50, top + 10, cx + 82, hip + 50), fill=INK, width=LINE * S)
    if outfit == "shirt":  # stripes like a basketball jersey / pambahay
        for y in range(top + 26, hip - 10, 30):
            d.line(P(cx - 48, y, cx + 50, y), fill=_shade(shirt, 1.35), width=7 * S)
    if outfit in ("polo", "tie", "uniform"):
        d.polygon(P(cx - 22, top, cx, top + 22, cx - 4, top + 34, cx - 30, top + 12), fill=(250, 250, 250), outline=INK)
        d.polygon(P(cx + 22, top, cx, top + 22, cx + 4, top + 34, cx + 30, top + 12), fill=(250, 250, 250), outline=INK)
    if outfit == "tie":
        d.polygon(P(cx - 7, top + 22, cx + 7, top + 22, cx + 11, top + 80, cx, top + 94, cx - 11, top + 80),
                  fill=(200, 45, 50), outline=INK)
    if outfit == "uniform":
        d.rectangle(P(cx + 14, top + 40, cx + 40, top + 62), outline=INK, width=3 * S)
    if outfit == "apron":
        d.rounded_rectangle(P(cx - 40, top + 30, cx + 40, hip + 20), radius=10 * S, fill=(250, 246, 235), outline=INK,
                            width=4 * S)
    if outfit == "vest":
        for y in (top + 50, top + 82):
            d.rectangle(P(cx - 52, y, cx + 54, y + 10), fill=(250, 220, 60), outline=INK, width=2 * S)
    if "lanyard" in extras:
        d.line(P(cx - 20, top + 2, cx, top + 50, cx + 20, top + 2), fill=(60, 110, 200), width=4 * S)
        d.rounded_rectangle(P(cx - 14, top + 48, cx + 14, top + 82), radius=3 * S, fill=(255, 255, 255), outline=INK,
                            width=3 * S)

    # stick arms
    shoulders = ((cx - 44, top + 14), (cx + 44, top + 14))
    hands = {"stand": ((cx - 78, hip - 10), (cx + 78, hip - 10)),
             "wave": ((cx - 78, hip - 10), (cx + 120, top - 70)),
             "wave2": ((cx - 78, hip - 10), (cx + 140, top - 30)),
             "celebrate": ((cx - 120, top - 80), (cx + 120, top - 80)),
             "point": ((cx - 78, hip - 10), (cx + 160, top + 20)),
             "think": ((cx - 78, hip - 10), (cx + 30, hy + 80)),
             "phone": ((cx - 78, hip - 10), (cx + 84, hy + 30)),
             "walk1": ((cx - 92, hip - 34), (cx + 68, hip + 8)),
             "walk2": ((cx - 68, hip + 8), (cx + 92, hip - 34)),
             "run1": ((cx - 104, top - 8), (cx + 84, hip + 4)),
             "run2": ((cx - 84, hip + 4), (cx + 104, top - 8)),
             "sit": ((cx - 52, hip + 46), (cx + 52, hip + 46)),
             "give": ((cx - 78, hip - 10), (cx + 150, top + 60)),
             "give2": ((cx - 78, hip - 10), (cx + 176, top + 48)),
             "work1": ((cx - 78, hip - 10), (cx + 92, top - 72)),
             "work2": ((cx - 78, hip - 10), (cx + 124, top + 44)),
             "count1": ((cx - 30, top + 84), (cx + 34, top + 74)),
             "count2": ((cx - 30, top + 84), (cx + 56, top + 26)),
             }.get(pose, ((cx - 78, hip - 10), (cx + 78, hip - 10)))
    if prop == "phone":
        hands = (hands[0], (cx + 84, hy + 30))
    if prop == "box":
        hands = (hands[0], (cx + 100, top + 60))
    for sh, hand in zip(shoulders, hands):
        mid = ((sh[0] + hand[0]) / 2 + (8 if hand[0] > sh[0] else -8), (sh[1] + hand[1]) / 2 + 10)
        line([sh, mid, hand], width=9)
        ell(hand[0], hand[1], 12, 12, skin, width=4)

    # neck + head
    line([(cx, neck_y - 10), (cx, top + 4)], width=9)
    if hair in ("long", "bun") or (gender == "female" and hair == "gray"):
        d.rounded_rectangle(P(cx - rx - 16, hy - 50, cx + rx + 16, hy + ry + 26), radius=60 * S, fill=hair_col,
                            outline=INK, width=LINE * S)
    for sx in (-1, 1):
        ell(cx + sx * (rx + 2), hy + 12, 14, 20, skin, width=5)
    ell(cx, hy, rx, ry, skin)
    # soft 3D shading on the right side of the face
    shade = Image.new("L", img.size, 0)
    ImageDraw.Draw(shade).ellipse(P(cx - rx + 8, hy - ry + 8, cx + rx - 8, hy + ry - 8), fill=255)
    cut = Image.new("L", img.size, 0)
    ImageDraw.Draw(cut).ellipse(P(cx - rx - 40, hy - ry - 30, cx + rx - 26, hy + ry + 10), fill=255)
    from PIL import ImageChops
    mask = ImageChops.subtract(shade, cut)
    img.paste(Image.new("RGBA", img.size, _shade(skin, 0.86) + (255,)), (0, 0), mask)
    # hair
    if hair != "bald":
        hm = Image.new("L", img.size, 0)
        hd = ImageDraw.Draw(hm)
        hd.ellipse(P(cx - rx, hy - ry, cx + rx, hy + ry), fill=255)
        hd.rectangle(P(0, hy - 34 if hair in ("bowl", "curly", "gray") else hy - 50, cw, ch), fill=0)
        img.paste(Image.new("RGBA", img.size, hair_col + (255,)), (0, 0), hm)
        if hair == "curly":
            for a in range(190, 351, 20):
                r = math.radians(a)
                ell(cx + rx * math.cos(r), hy + ry * math.sin(r), 18, 18, hair_col, width=4)
        if hair == "bun":
            ell(cx, hy - ry - 14, 30, 26, hair_col)
    else:  # bald: little gray tufts above the ears
        for sx in (-1, 1):
            ell(cx + sx * (rx - 6), hy - 18, 14, 22, (170, 170, 175), outline=None)
    d.ellipse(P(cx - rx, hy - ry, cx + rx, hy + ry), outline=INK, width=LINE * S)

    # face
    ey = hy - 18
    for sx in (-22, 22):
        ex = cx + sx
        if blink:
            line([(ex - 13, ey), (ex + 13, ey)], width=5)
        elif expression in ("happy", "proud") and not talking:
            d.arc(P(ex - 13, ey - 8, ex + 13, ey + 14), 200, 340, fill=INK, width=5 * S)
        else:
            big = 1.25 if expression == "surprised" else 1.0
            ell(ex, ey, 14 * big, 17 * big, (255, 255, 255), width=4)
            ell(ex + (2 if sx < 0 else -2), ey + (4 if expression in ("sad", "crying") else 1), 6, 7, INK, outline=None)
    for side in (-1, 1):
        bx, by = cx + side * 22, ey - 28
        if expression in ("sad", "worried", "crying"):
            line([(bx - side * 14, by - 2), (bx + side * 12, by + 6)], width=5)
        elif expression == "angry":
            line([(bx - side * 14, by + 8), (bx + side * 12, by - 4)], width=6)
        elif expression == "surprised":
            line([(bx - 12, by - 8), (bx + 12, by - 8)], width=5)
        else:
            line([(bx - 12, by), (bx + 12, by)], width=5)
    # big nose
    ell(cx + 4, hy + 18, 17, 22, _shade(skin, 0.92), width=5)
    my = hy + 56
    if "mustache" in extras:
        d.chord(P(cx - 40, my - 22, cx + 44, my + 10), 180, 360, fill=hair_col if hair_col != (38, 34, 34) else INK)
    if talking:
        ell(cx + 2, my + 6, 14, 10, (130, 35, 45), width=4)
    elif expression in ("happy", "proud"):
        d.chord(P(cx - 26, my - 10, cx + 28, my + 22), 0, 180, fill=(130, 35, 45), outline=INK, width=4 * S)
    elif expression in ("sad", "crying", "worried"):
        d.arc(P(cx - 16, my + 2, cx + 18, my + 24), 200, 340, fill=INK, width=5 * S)
    elif expression == "surprised":
        ell(cx + 2, my + 8, 10, 13, (130, 35, 45), width=4)
    elif expression == "angry":
        line([(cx - 16, my + 10), (cx + 18, my + 4)], width=5)
    else:
        line([(cx - 12, my + 6), (cx + 14, my + 6)], width=5)
    if "beard" in extras:
        d.arc(P(cx - rx + 14, hy - 10, cx + rx - 14, hy + ry + 4), 30, 150, fill=hair_col, width=14 * S)
    if "glasses" in extras:
        for sx in (-22, 22):
            d.ellipse(P(cx + sx - 19, ey - 19, cx + sx + 19, ey + 19), outline=INK, width=4 * S)
        d.line(P(cx - 3, ey - 2, cx + 3, ey - 2), fill=INK, width=4 * S)
    if "earrings" in extras:
        for sx in (-1, 1):
            ell(cx + sx * (rx + 2), hy + 36, 6, 6, (245, 200, 60), width=2)
    if gender == "female" and hair != "bald":
        ell(cx + 52, hy - 66, 11, 8, (240, 110, 150), width=3)
        for sx in (-22, 22):  # lashes
            line([(cx + sx + (12 if sx > 0 else -12), ey - 12), (cx + sx + (19 if sx > 0 else -19), ey - 19)], width=3)
    if expression == "crying" and not blink:
        for sx in (-22, 22):
            d.polygon(P(cx + sx - 6, ey + 18, cx + sx + 6, ey + 18, cx + sx, ey + 40), fill=(90, 170, 240))

    # hats (sized for the oval head)
    ht = hy - ry  # top of head
    if hat == "hard_hat":
        d.chord(P(cx - rx - 4, ht - 12, cx + rx + 4, hy + 10), 180, 360, fill=(255, 196, 30), outline=INK, width=LINE * S)
        d.rounded_rectangle(P(cx - rx - 22, hy - 12, cx + rx + 22, hy + 4), radius=6 * S, fill=(255, 196, 30),
                            outline=INK, width=5 * S)
    elif hat == "cap":
        d.chord(P(cx - rx + 2, ht - 8, cx + rx - 2, hy - 6), 180, 360, fill=(205, 55, 50), outline=INK, width=LINE * S)
        d.rounded_rectangle(P(cx - 10, hy - 52, cx + rx + 46, hy - 36), radius=7 * S, fill=(175, 40, 40), outline=INK,
                            width=5 * S)
    elif hat == "helmet":
        d.chord(P(cx - rx - 12, ht - 16, cx + rx + 12, hy + 6), 172, 368, fill=(40, 120, 200), outline=INK,
                width=LINE * S)
        d.rounded_rectangle(P(cx - rx + 10, hy - 72, cx + rx - 10, hy - 54), radius=8 * S, fill=(30, 40, 60),
                            outline=INK, width=4 * S)
    elif hat == "salakot":
        d.polygon(P(cx - rx - 70, hy - 40, cx, ht - 70, cx + rx + 70, hy - 40), fill=(222, 184, 110))
        for k in range(-3, 4):
            d.line(P(cx, ht - 66, cx + k * 44, hy - 44), fill=(175, 135, 70), width=3 * S)
        d.line(P(cx - rx - 70, hy - 40, cx, ht - 70, cx + rx + 70, hy - 40, cx - rx - 70, hy - 40), fill=INK,
               width=LINE * S)
    elif hat == "nurse_cap":
        d.polygon(P(cx - 50, ht + 16, cx + 50, ht + 16, cx + 40, ht - 26, cx - 40, ht - 26), fill=(255, 255, 255),
                  outline=INK)
        d.rectangle(P(cx - 6, ht - 18, cx + 6, ht + 8), fill=(220, 50, 50))
        d.rectangle(P(cx - 13, ht - 11, cx + 13, ht + 1), fill=(220, 50, 50))
    elif hat == "chef_hat":
        d.rounded_rectangle(P(cx - 62, ht - 14, cx + 62, ht + 30), radius=6 * S, fill=(255, 255, 255), outline=INK,
                            width=4 * S)
        for dx in (-40, 0, 40):
            ell(cx + dx, ht - 34, 34, 32, (255, 255, 255), width=4)
    elif hat == "headset":
        d.arc(P(cx - rx - 8, ht - 8, cx + rx + 8, hy + 40), 190, 350, fill=(40, 40, 48), width=10 * S)
        for sx in (-1, 1):
            ell(cx + sx * (rx + 4), hy + 10, 16, 24, (40, 40, 48), width=4)
        d.line(P(cx - rx - 4, hy + 26, cx - 30, hy + 64), fill=(40, 40, 48), width=5 * S)
    elif hat == "graduation":
        d.polygon(P(cx - 120, ht + 14, cx, ht - 30, cx + 120, ht + 14, cx, ht + 52), fill=INK)
        d.line(P(cx + 80, ht + 14, cx + 96, ht + 70), fill=(240, 190, 40), width=5 * S)

    # things the actions hold
    if pose in ("work1", "work2"):  # hammer
        hx, hyy = hands[1]
        d.line(P(hx, hyy + 16, hx, hyy - 70), fill=(150, 100, 55), width=9 * S)
        d.rounded_rectangle(P(hx - 30, hyy - 92, hx + 30, hyy - 66), radius=4 * S, fill=(120, 125, 135), outline=INK,
                            width=4 * S)
    if pose in ("give", "give2", "count1", "count2"):
        for i, (hx, hyy) in enumerate(hands if pose.startswith("count") else hands[1:]):
            d.rounded_rectangle(P(hx - 6, hyy - 30 - i * 4, hx + 58, hyy + 2), radius=4 * S, fill=(120, 200, 120),
                                outline=INK, width=4 * S)
            ell(hx + 26, hyy - 14, 8, 8, (90, 170, 90), outline=None)
            ell(hx, hyy, 12, 12, skin, width=4)

    # props
    if prop == "phone":
        d.rounded_rectangle(P(hands[1][0] - 12, hands[1][1] - 44, hands[1][0] + 12, hands[1][1] + 6), radius=5 * S,
                            fill=(70, 140, 220), outline=INK, width=4 * S)
        ell(hands[1][0], hands[1][1], 12, 12, skin, width=4)
    elif prop == "box":
        d.rounded_rectangle(P(cx + 70, top + 30, cx + 170, top + 100), radius=6 * S, fill=(130, 82, 50), outline=INK,
                            width=LINE * S)
    elif prop == "money":
        hx, hyy = hands[1]
        d.rounded_rectangle(P(hx - 8, hyy - 34, hx + 64, hyy + 4), radius=5 * S, fill=(120, 200, 120), outline=INK,
                            width=4 * S)

    scale *= 1.2  # thin bodies read smaller than round ones
    if age == "child":
        scale *= 0.72
    elif age == "old":
        scale *= 0.96
    out = img.resize((int(cw * scale), int(ch * scale)), Image.LANCZOS)
    bbox = out.getbbox()
    if bbox:
        out = out.crop((0, 0, out.width, bbox[3]))
    k = out.width / cw
    out.info["head"] = (cx * k, hy * k, rx * 1.15 * k)
    return out
