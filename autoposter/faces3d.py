"""Flat cartoon faces that are pasted on the blocky 3D heads (one picture per mood, open mouth, blink)."""
from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw

INK = (40, 28, 24)
MOODS = ("happy", "joy", "neutral", "worried", "sad", "surprised", "angry")
EXPRESSION_FACE = {"happy": "happy", "proud": "joy", "neutral": "neutral", "worried": "worried", "sad": "sad",
                   "crying": "sad", "surprised": "surprised", "angry": "angry"}


@lru_cache(maxsize=64)
def face(mood: str = "happy", talking: bool = False, blink: bool = False, lashes: bool = False) -> Image.Image:
    W = 512
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    closed = blink or mood == "joy"
    for x in (170, 342):
        if closed:
            if mood == "joy" and not blink:
                d.arc((x - 44, 200, x + 44, 290), 200, 340, fill=INK, width=14)
            else:
                d.line((x - 40, 250, x + 40, 250), fill=INK, width=12)
            continue
        big = 1.2 if mood == "surprised" else 1.0
        d.ellipse((x - 46 * big, 245 - 55 * big, x + 46 * big, 245 + 55 * big), fill=(255, 255, 255), outline=INK, width=10)
        py = 262 if mood in ("worried", "sad") else 252
        d.ellipse((x - 22, py - 32, x + 20, py + 32), fill=INK)
        d.ellipse((x - 12, py - 22, x + 2, py - 6), fill=(255, 255, 255))
        if lashes:
            side = -1 if x < 256 else 1
            d.line((x + side * 30, 200, x + side * 52, 178), fill=INK, width=9)
    if mood in ("worried", "sad"):
        d.line((120, 172, 210, 150), fill=INK, width=14); d.line((300, 150, 392, 172), fill=INK, width=14)
    elif mood == "surprised":
        d.line((120, 140, 210, 128), fill=INK, width=14); d.line((300, 128, 392, 140), fill=INK, width=14)
    elif mood == "angry":
        d.line((120, 150, 210, 180), fill=INK, width=16); d.line((300, 180, 392, 150), fill=INK, width=16)
    else:
        d.line((124, 160, 214, 156), fill=INK, width=14); d.line((298, 156, 388, 160), fill=INK, width=14)
    # mouth
    if talking:
        d.ellipse((216, 330, 296, 410), fill=(120, 30, 40), outline=INK, width=10)
        d.ellipse((236, 375, 276, 402), fill=(230, 110, 120))
    elif mood in ("worried", "sad"):
        d.arc((206, 340, 306, 410), 200, 340, fill=INK, width=12)
    elif mood == "surprised":
        d.ellipse((226, 340, 286, 410), fill=(120, 30, 40), outline=INK, width=10)
    elif mood == "angry":
        d.line((210, 380, 300, 370), fill=INK, width=12)
    elif mood == "neutral":
        d.arc((216, 330, 296, 380), 20, 160, fill=INK, width=12)
    else:
        d.chord((190, 315, 322, 415), 0, 180, fill=(120, 30, 40), outline=INK, width=10)
    if mood == "sad" and not blink:
        for x in (150, 362):
            d.polygon([(x - 14, 300), (x + 14, 300), (x, 350)], fill=(90, 170, 240))
    d.ellipse((92, 305, 150, 335), fill=(250, 150, 150, 140)); d.ellipse((362, 305, 420, 335), fill=(250, 150, 150, 140))
    return im
