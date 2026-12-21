"""Plans the next reel: continue the current story series (Part 2, Part 3...) or start a new one with
a different kind of person and a different money lesson, so the Page does not repeat itself."""
from __future__ import annotations

import random

from .config import PageConfig

CHARACTERS = [
    "jeepney driver", "tindera sa palengke", "call center agent", "OFW sa Saudi", "OFW na nurse sa Dubai",
    "seaman", "estudyante sa kolehiyo", "fresh graduate sa unang trabaho", "single mom na online seller",
    "construction worker", "delivery rider", "may-ari ng sari-sari store", "magsasaka sa probinsya",
    "bagong kasal na mag-asawa", "retiradong guro", "barbero", "tricycle driver", "kasambahay",
    "BPO team leader na baon sa utang", "panganay na breadwinner ng pamilya", "tindero ng fishball",
    "public school teacher", "security guard", "vlogger na nagsisimula pa lang",
]
LESSONS = [
    "pag-iipon gamit ang simpleng budget (hal. 50-30-20)", "pag-alis sa utang: credit card, 5-6, online lending",
    "emergency fund", "pagsisimula ng maliit na negosyo", "pag-iwas sa scam, investment scam at networking",
    "pagtanggi sa pautang ng kamag-anak", "side hustle para sa dagdag kita", "paluwagan vs. pag-iipon sa bangko",
    "paghahanda sa pagtanda: SSS, Pag-IBIG MP2", "insurance at HMO para sa pamilya",
    "lifestyle inflation tuwing may bonus o 13th month", "tamang budget ng padala",
    "pag-iipon para sa sariling bahay o lupa", "sugal, e-sabong at online casino",
    "pagtuturo ng tamang paghawak ng pera sa anak", "utang na loob at pera sa pamilya",
]


def last_series_entry(history: list[dict]) -> dict | None:
    for h in reversed(history):
        if h.get("format") == "reel":
            return h if h.get("series") else None
    return None


def plan_next(history: list[dict], cfg: PageConfig, rnd: random.Random | None = None) -> dict:
    rnd = rnd or random.Random()
    parts = max(1, cfg.series_parts)
    last = last_series_entry(history)
    if last and parts > 1 and int(last.get("part", 1)) < int(last.get("parts", parts)):
        series_entries = [h for h in history if h.get("series") == last["series"] and h.get("format") == "reel"]
        return {
            "series": last["series"], "part": int(last["part"]) + 1, "parts": int(last.get("parts", parts)),
            "character": last.get("character", ""), "lesson": last.get("lesson", ""),
            "cast": last.get("cast", []),
            "story_so_far": [f"Part {h.get('part')}: {h.get('summary', h.get('title', ''))}" for h in series_entries],
        }
    recent = [h for h in history if h.get("format") == "reel"][-12:]
    used_chars = {h.get("character") for h in recent}
    used_lessons = {h.get("lesson") for h in recent}
    chars = cfg.story_characters or CHARACTERS
    lessons = cfg.story_lessons or LESSONS
    char = rnd.choice([c for c in chars if c not in used_chars] or chars)
    lesson = rnd.choice([l for l in lessons if l not in used_lessons] or lessons)
    return {"series": "", "part": 1, "parts": parts, "character": char, "lesson": lesson, "cast": [],
            "story_so_far": []}
