"""Reel shots with moving 3D people (pre-rendered loops, see actor3d.py) in pre-rendered 3D rooms."""
from __future__ import annotations

import math
import random
import re

from PIL import Image

from . import actor3d as A
from . import cartoon as C

W, H = 1080, 1920
SET_FOR = {"room": "home", "karinderya": "home", "block_house": "home", "night": "home", "wood": "home",
           "red_house": "outdoor", "grass": "outdoor", "barangay": "outdoor", "province": "outdoor",
           "beach": "outdoor", "city_street": "outdoor", "saudi": "outdoor", "airport_departure": "outdoor",
           "airport_arrival": "outdoor", "sari_sari": "store", "market": "store", "office": "office",
           "school": "office"}
STAGE_SCALE = 0.68   # people a bit smaller than the room's front line, so the room shows
SLOTS = {1: [0.0], 2: [-1.05, 1.05], 3: [-1.7, 0.0, 1.7], 4: [-2.0, -0.7, 0.7, 2.0]}


def available() -> bool:
    try:
        A.meta()
        return True
    except (OSError, ValueError):
        return False


def choose_loop(c: dict, talks: bool) -> tuple[str, str]:
    """(loop while moving/acting, loop to rest in)."""
    action, pose, expr, prop = c.get("action", "none"), c.get("pose", "stand"), c.get("expression", "neutral"), c.get("prop", "none")
    if prop == "phone" or pose == "phone":
        rest = "phone"
    elif pose == "wave":
        rest = "wave"
    elif pose == "celebrate":
        rest = "celebrate"
    elif pose == "point":
        rest = "point"
    elif pose == "think":
        rest = "think"
    elif expr in ("sad", "crying"):
        rest = "sad"
    elif expr == "angry":
        rest = "angry"
    elif talks:
        rest = "talk"
    else:
        rest = "idle"
    act = {"give": "give", "count": "count", "sit": "sit", "jump": "celebrate", "work": "talk",
           "walk_in": "walk", "walk_out": "walk", "run_in": "run"}.get(action)
    if action in ("give", "count", "sit", "jump", "work"):
        rest = act
    item = c.get("item", "")
    if item == "wallet" and rest in ("idle", "talk", "sad", "think", "angry") and A.has_loop("wallet"):
        rest = "wallet"
    elif item == "parcel" and rest in ("idle", "talk") and A.has_loop("carry"):
        rest = "carry"
    elif item == "phone" and rest in ("idle", "talk", "think", "sad", "happy") and pose != "phone":
        rest = "scroll" if A.has_loop("scroll") else "phone"
    if prop == "money" and rest in ("idle", "talk"):
        rest = "give" if talks else "count"
    return (act or rest), rest


class Actor:
    def __init__(self, c: dict, spec: dict, x: float, talks: bool, dur: float):
        self.c, self.x, self.talks, self.dur = c, x, talks, dur
        self.look = A.look(spec)
        self.moving, self.rest = choose_loop(c, talks)
        for name in (self.moving, self.rest):
            if not A.has_loop(name):
                self.moving = self.rest = "idle"
        self.phase = random.randint(0, 11)
        self.blink_at = random.uniform(0.5, 2.0)
        self.action = c.get("action", "none")
        side = -1 if x < 0 else 1
        self.enter_from = x + side * 4.2 if self.action in ("walk_in", "run_in") else None
        if self.action in ("walk_in", "run_in"):
            self.enter_from = x - 4.2 if x <= 0 else x + 4.2

    def state(self, t: float, speech: float) -> tuple[str, int, float, bool]:
        """loop, frame index, x position (units), mirror."""
        fps = A.meta()["fps"]
        idx = int(t * fps) + self.phase
        if self.action in ("walk_in", "run_in"):
            d = 0.9 if self.action == "run_in" else 1.6
            if t < d:
                k = t / d
                k = 1 - (1 - k) ** 2
                x = self.enter_from + (self.x - self.enter_from) * k
                return self.moving, idx, x, self.enter_from > self.x
            return self.rest, idx, self.x, False
        if self.action == "walk_out":
            go = max(0.6, self.dur - 1.7)
            if t >= go:
                end = self.x + (4.5 if self.x >= 0 else -4.5)
                k = min(1.0, (t - go) / 1.7) ** 1.6
                return self.moving, idx, self.x + (end - self.x) * k, end < self.x
            return self.rest, idx, self.x, False
        loop = self.rest
        if self.talks and loop == "idle" and t < speech:
            loop = "talk"
        return loop, idx, self.x, False

    def draw(self, canvas: Image.Image, room_info: dict, t: float, speech: float, zoom_k: float = 1.0):
        loop, idx, x, mirror = self.state(t, speech)
        talking = self.talks and t < speech and (int(t * 12) // 2) % 2 == 0
        blink = (t - self.blink_at) % 3.1 < 0.12
        img, head = A.frame(self.look, loop, idx, self.c.get("expression", "happy"), talking, blink, mirror)
        gx, gy, ppu = A.stage_point(room_info, x * STAGE_SCALE)
        ppu *= STAGE_SCALE
        k = ppu / A.px_per_unit()
        if abs(k - 1) > 0.01:
            img = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.BILINEAR)
        sh = A.shadow(int(ppu * 1.25))
        canvas.alpha_composite(sh, (int(gx - sh.width / 2), int(gy - sh.height / 2)))
        fx, fy = img.width / 2, A.feet_y() * k
        canvas.alpha_composite(img, (int(gx - fx), int(gy - fy)))
        return (gx, gy - (A.feet_y() - head["y"]) * k, head["r"] * k)


class Beat3D:
    def __init__(self, beat: dict, cast: dict, duration: float, speech: float, times, index: int = 0):
        from .video import chunk_times, chunk_words
        self.b, self.dur, self.speech, self.shot = beat, duration, speech, beat["shot"]
        place = "outdoor" if self.shot == "ending" else SET_FOR.get(beat.get("background", ""), "home")
        self.cam = "ab"[index % 2]
        chars = [dict(c) for c in beat.get("characters", []) if c["id"] in cast]
        self.item = beat.get("item", "") if A.has_prop(beat.get("item", "")) else ""
        if self.item and chars:  # the person who speaks (or the first one) holds / uses the item
            who = next((c for c in chars if c["id"] == beat.get("speaker")), chars[0])
            who["item"] = self.item
        self.item_card = A.item_card(self.item) if self.item and self.shot not in ("compare", "call") else None
        if self.shot == "ending" and not chars:
            chars = [{"id": cid, "expression": "happy", "pose": "wave", "prop": "none", "action": "none"} for cid in list(cast)[:2]]
        self.halves = None
        if self.shot in ("compare", "call") and len(chars) >= 2:
            self.halves = []
            for j, c in enumerate(chars[:2]):
                bg, info = A.room(place, "ab"[(index + j) % 2])
                self.halves.append((bg, info, Actor(c, cast[c["id"]], 0.0, c["id"] == beat.get("speaker"), duration)))
            if self.shot == "compare":
                labels = (beat.get("top_label") or "MALI", beat.get("bottom_label") or "TAMA")
            else:
                labels = (beat.get("top_place") or "SAUDI", beat.get("bottom_place") or "PINAS")
            self.split_bg = C.compare_background(*labels) if self.shot == "compare" else None
            self.labels = labels
        else:
            self.bg, self.info = A.room(place, self.cam)
            xs = SLOTS.get(len(chars), SLOTS[4])
            self.actors = [Actor(c, cast[c["id"]], x, c["id"] == beat.get("speaker"), duration)
                           for c, x in zip(chars, xs)]
        self.over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if beat.get("pill"):
            p = C.pill(beat["pill"], beat.get("pill_icon") or "!",
                       (34, 90, 54) if beat.get("pill_icon") == "₱" else (122, 34, 40))
            self.over.alpha_composite(p, ((W - p.width) // 2, 110))
        if self.shot == "ending":
            sp = C.share_pills(); self.over.alpha_composite(sp, ((W - sp.width) // 2, 230))
        if beat.get("sign"):
            style = beat.get("sign_style") or "red"
            s = C.sign(beat["sign"], style)
            y = {"stamp": 260, "banner": 360}.get(style, 330)
            self.over.alpha_composite(s, ((W - s.width) // 2, y))
        self.bubble = C.bubble(beat["bubble"], tail_right=False) if beat.get("bubble") else None
        hl = {re.sub(r"[^\w₱%]", "", w.lower()) for ph in beat.get("highlight", []) for w in ph.split()}
        chunks = chunk_words(beat["narration"])
        self.caps = list(zip(chunk_times(chunks, speech, times), [C.caption(c, hl) for c in chunks]))
        self.zoom_dir = index % 3
        self.closeup = bool(beat.get("closeup"))

    def _camera(self, img: Image.Image, t: float, focus: tuple[float, float] | None) -> Image.Image:
        k = t / max(0.5, self.dur)
        z = (1.5 if self.closeup else 1.0) + (0.07 * k if self.zoom_dir != 1 else 0.07 * (1 - k))
        cw, ch = W / z, H / z
        fx, fy = focus or (W / 2, H * 0.5)
        x0 = min(max(0, fx - cw / 2 + (self.zoom_dir - 1) * 20 * k), W - cw)
        y0 = min(max(0, fy - ch * 0.5), H - ch)
        return img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))

    def frame(self, t: float) -> Image.Image:
        if self.halves:
            img = Image.new("RGBA", (W, H))
            for j, (bg, info, actor) in enumerate(self.halves):
                full = bg.convert("RGBA")
                hx, hy, hr = actor.draw(full, info, t, self.speech)
                band = full.crop((0, int(hy - 330), W, int(hy - 330) + H // 2))
                img.paste(band, (0, j * H // 2))
            from PIL import ImageDraw
            d = ImageDraw.Draw(img)
            d.line((0, H // 2, W, H // 2), fill=C.INK, width=10)
            for j, text in enumerate(self.labels):
                color = ((210, 50, 45), (40, 150, 75))[j] if self.shot == "compare" else ((60, 90, 150), (60, 90, 150))[j]
                f = C.F(C.BLACK, 58)
                tw, th = C.text_size(C.drawable(text).upper(), f)
                y = 40 + j * H // 2
                d.rounded_rectangle((50, y, 50 + tw + 70, y + th + 40), radius=20, fill=color, outline=C.INK, width=6)
                d.text((85, y + 10), C.drawable(text).upper(), font=f, fill=(255, 255, 255))
        else:
            img = self.bg.convert("RGBA")
            heads = [a.draw(img, self.info, t, self.speech) for a in self.actors]
            focus = None
            if heads:
                focus = (sum(h[0] for h in heads) / len(heads), sum(h[1] for h in heads) / len(heads) + 420)
            img = self._camera(img, t, focus)
            if self.bubble and heads:
                who = next((h for a, h in zip(self.actors, heads) if a.c["id"] == self.b.get("speaker")), heads[0])
                bx = max(20, min(W - self.bubble.width - 20, int(W / 2 - self.bubble.width / 2)))
                pop = min(1.0, t / 0.2)
                if pop > 0.05:
                    bub = self.bubble if pop >= 1 else self.bubble.resize((max(1, int(self.bubble.width * pop)), max(1, int(self.bubble.height * pop))))
                    img.alpha_composite(bub, (bx + (self.bubble.width - bub.width) // 2, 470))
                _ = who
            if self.item_card is not None and t > 0.25:
                pop = min(1.0, (t - 0.25) / 0.25)
                bob = int(8 * math.sin(t * 3))
                card = self.item_card
                if pop < 1:
                    card = card.resize((max(1, int(card.width * pop)), max(1, int(card.height * pop))))
                side = W - self.item_card.width - 40
                img.alpha_composite(card, (side + (self.item_card.width - card.width) // 2,
                                           190 + (self.item_card.height - card.height) // 2 + bob))
        img.alpha_composite(self.over)
        cap = None
        for st, c in self.caps:
            if t + 1e-6 >= st:
                cap = c
        if cap is not None:
            img.alpha_composite(cap, (0, C.CAPTION_Y - cap.height // 2))
        return img.convert("RGB")


_ = math
