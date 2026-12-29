"""Moving 3D cartoon people for reels, without rendering 3D on GitHub: every motion loop (walk, talk, give
money...) was rendered once in Blender (tools/make_3d_assets.py) with a white shirt and pants plus a colour
mask. Here each frame is recoloured for the character, gets hair, hat and a face, and is placed in a room."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from . import faces3d

ASSETS = Path(__file__).resolve().parent / "assets3d"
ALBEDO = 0.85  # the white the loops were rendered with


def hex_lin(h: str, default=(0.25, 0.45, 0.85)) -> tuple[float, float, float]:
    try:
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except (ValueError, AttributeError, IndexError):
        return default


@lru_cache(maxsize=1)
def meta() -> dict:
    return json.loads((ASSETS / "assets.json").read_text())


@lru_cache(maxsize=64)
def _sheet(name: str) -> Image.Image:
    return Image.open(ASSETS / f"{name}.webp").convert("RGBA")


def _cell(name: str, index: int, size: tuple[int, int], cols: int) -> Image.Image:
    w, h = size
    x, y = (index % cols) * w, (index // cols) * h
    return _sheet(name).crop((x, y, x + w, y + h))


def loop_frames(loop: str) -> list[dict]:
    return meta()["loops"][loop]


def has_loop(loop: str) -> bool:
    return loop in meta()["loops"]


@lru_cache(maxsize=600)
def _body(loop: str, index: int, shirt: tuple, pants: tuple, skin: tuple) -> Image.Image:
    m = meta()
    size, cols = tuple(m["size"]), m["cols"]
    beauty = np.asarray(_cell(f"loop_{loop}", index, size, cols)).astype(np.float32)
    mask = np.asarray(_cell(f"mask_{loop}", index, size, cols).convert("RGB")).astype(np.float32) / 255.0
    rgb, alpha = beauty[..., :3], beauty[..., 3:]
    out = rgb.copy()
    shade = rgb.mean(axis=2, keepdims=True)  # light and shadow from the white render
    for ch, color, ref in ((0, shirt, ALBEDO * 255 * 0.95), (1, pants, ALBEDO * 255 * 0.95), (2, skin, 236.0)):
        w = mask[..., ch:ch + 1]
        c = np.array(color, dtype=np.float32) / 1000.0
        out = out * (1 - w) + np.clip(shade / ref * c * 255, 0, 255) * w
    return Image.fromarray(np.concatenate([out, alpha], axis=2).clip(0, 255).astype(np.uint8), "RGBA")


@lru_cache(maxsize=64)
def _hair(name: str, view: str, color: tuple) -> tuple[Image.Image, dict] | None:
    key = f"{name}_{view}"
    info = meta()["hair"].get(key)
    if not info:
        return None
    m = meta()
    img = _cell("hair", info["index"], tuple(m["size"]), m["hair_cols"])
    a = np.asarray(img).astype(np.float32)
    a[..., :3] = np.clip(a[..., :3] * (np.array(color, dtype=np.float32) / ALBEDO), 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA"), info


def _paste_at_head(canvas: Image.Image, layer: Image.Image, src_head: dict, dst_head: dict, tilt: float):
    """Moves a layer rendered around src_head so that it sits on dst_head (both x, y, r in pixels)."""
    k = dst_head["r"] / max(1.0, src_head["r"])
    if abs(k - 1) > 0.01:
        layer = layer.resize((max(1, int(layer.width * k)), max(1, int(layer.height * k))), Image.BILINEAR)
    cx, cy = src_head["x"] * k, src_head["y"] * k
    if abs(tilt) > 0.5:
        layer = layer.rotate(tilt, resample=Image.BILINEAR, center=(cx, cy))
    canvas.alpha_composite(layer, (int(dst_head["x"] - cx), int(dst_head["y"] - cy)))


SKINS = {"light": (1.0, 0.84, 0.68), "medium": (0.94, 0.72, 0.52), "dark": (0.7, 0.5, 0.34)}


def look(spec: dict) -> dict:
    """Cast entry -> colours and hair for the 3D person."""
    hair = spec.get("hair") or ("long" if spec.get("gender") == "female" else "fluffy")
    hair = {"bowl": "fluffy", "curly": "fluffy", "gray": "short", "long": "long", "bun": "bun", "bald": "bald"}.get(hair, "fluffy")
    old = spec.get("age") == "old" or spec.get("hair") == "gray"
    palette = [(0.12, 0.08, 0.06), (0.95, 0.42, 0.1), (0.35, 0.2, 0.1), (0.08, 0.06, 0.05), (0.85, 0.65, 0.3)]
    hcol = (0.75, 0.75, 0.78) if old else palette[sum(map(ord, spec.get("id", "a"))) % len(palette)]
    hat = {"cap": "cap", "hard_hat": "hardhat", "helmet": "cap", "salakot": "salakot", "chef_hat": "chef"}.get(spec.get("hat", ""), "")
    hat_col = {"cap": (0.85, 0.2, 0.18), "hardhat": (1.0, 0.78, 0.15), "salakot": (0.85, 0.65, 0.35),
               "chef": (1, 1, 1)}.get(hat, (1, 1, 1))
    if spec.get("hat") == "helmet":
        hat_col = (0.2, 0.45, 0.85)
    return {"shirt": hex_lin(spec.get("shirt") or "#4A78B5"), "pants": (0.22, 0.27, 0.48),
            "skin": SKINS.get(spec.get("skin"), SKINS["medium"]), "hair": hair, "hair_color": hcol,
            "hat": hat, "hat_color": hat_col, "lashes": spec.get("gender") == "female"}


def frame(lk: dict, loop: str, index: int, expression: str = "happy", talking: bool = False, blink: bool = False,
          mirror: bool = False) -> tuple[Image.Image, dict]:
    """One frame of a moving person (RGBA, loop canvas size) and its head position."""
    frames = loop_frames(loop)
    info = frames[index % len(frames)]
    def key(c):  # hashable, 0-1000
        return tuple(int(round(v * 1000)) for v in c)
    img = _body(loop, index % len(frames), key(lk["shirt"]), key(lk["pants"]), key(lk["skin"])).copy()
    head = dict(info)
    nod = info.get("nod", 0)
    face_head = dict(head, y=head["y"] + head["r"] * 0.012 * nod)
    mood = faces3d.EXPRESSION_FACE.get(expression, "happy")
    fc = faces3d.face(mood, talking, blink, lk.get("lashes", False))
    size = int(head["r"] * 1.72)
    squash = 1.0
    shift = 0.0
    if info.get("view") == "side":
        squash, shift = 0.62, head["r"] * 0.66
    fc = fc.resize((max(1, int(size * squash)), max(1, int(size * (1 - 0.006 * abs(nod))))), Image.BILINEAR)
    if abs(info.get("tilt", 0)) > 0.5:
        fc = fc.rotate(info["tilt"], resample=Image.BILINEAR, expand=True)
    img.alpha_composite(fc, (int(face_head["x"] + shift - fc.width / 2), int(face_head["y"] - fc.height / 2 + head["r"] * 0.05)))
    view = info.get("view", "front")
    for name, color in ((f"hair_{lk['hair']}", lk["hair_color"]), (f"hat_{lk['hat']}" if lk["hat"] else "", lk["hat_color"])):
        if not name:
            continue
        got = _hair(name, view, tuple(color[:3]) if max(color) <= 1 else color)
        if got:
            layer, src = got
            _paste_at_head(img, layer, src, head, info.get("tilt", 0))
    if mirror:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
        head = dict(head, x=img.width - head["x"])
    return img, head


def feet_y() -> float:
    return meta()["feet_y"]


def px_per_unit() -> float:
    return meta()["px_per_unit"]


def room(place: str, cam: str) -> tuple[Image.Image, dict]:
    m = meta()["rooms"]
    key = f"{place}_{cam}" if f"{place}_{cam}" in m else "home_a"
    return Image.open(ASSETS / f"room_{key}.jpg").convert("RGB"), m[key]


def stage_point(info: dict, x_units: float) -> tuple[float, float, float]:
    """Ground pixel (x, y) and pixels per unit at a stage position, interpolated from the room samples."""
    xs = sorted(int(k) for k in info)
    x_units = max(xs[0], min(xs[-1], x_units))
    lo = max(k for k in xs if k <= x_units) if any(k <= x_units for k in xs) else xs[0]
    hi = min(k for k in xs if k >= x_units)
    a, b = info[str(lo)], info[str(hi)]
    f = 0 if hi == lo else (x_units - lo) / (hi - lo)
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


def shadow(width: int) -> Image.Image:
    w, h = max(4, width), max(2, width // 4)
    yy, xx = np.mgrid[0:h, 0:w]
    d = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    a = (np.clip(1 - d, 0, 1) ** 1.5 * 110).astype(np.uint8)
    img = np.zeros((h, w, 4), np.uint8); img[..., 3] = a
    return Image.fromarray(img, "RGBA")


_ = math


def has_prop(kind: str) -> bool:
    return bool(kind) and kind in meta().get("props", {}) and (ASSETS / f"prop_{kind}.webp").exists()


@lru_cache(maxsize=16)
def item_card(kind: str, size: int = 380) -> Image.Image:
    """The object the sentence talks about, in a round white card, so the viewer always SEES it."""
    from PIL import ImageDraw
    card = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.ellipse((8, 14, size - 4, size - 2), fill=(0, 0, 0, 70))
    d.ellipse((4, 4, size - 10, size - 10), fill=(255, 255, 255, 245), outline=(30, 30, 40), width=8)
    im = Image.open(ASSETS / f"prop_{kind}.webp").convert("RGBA")
    im.thumbnail((int(size * 0.68), int(size * 0.68)), Image.LANCZOS)
    card.alpha_composite(im, ((size - 6 - im.width) // 2, (size - 6 - im.height) // 2))
    return card
