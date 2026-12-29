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


TIP_TOPICS = [
    "5 paraan para makaipon kahit maliit ang sweldo", "mga gastos na hindi mo napapansin (latte factor)",
    "tamang gawin sa araw ng sweldo", "paano gumawa ng simpleng budget (50-30-20)",
    "paano makaahon sa utang hakbang-hakbang", "emergency fund: magkano at saan ilalagay",
    "mga senyales na scam ang investment", "negosyo ideas na kaya sa ₱1,000-₱5,000 na puhunan",
    "tamang paggamit ng 13th month at bonus", "ipon challenge na kaya ng kahit sino",
    "paano tumanggi sa pautang nang hindi nag-aaway", "mga pagkakamali sa pera ng mga bagong sweldo",
    "matipid na grocery at palengke tips", "paano mag-ipon para sa sariling bahay",
    "pera tips para sa mag-asawa", "paano turuan ang anak sa pera", "side hustle na pwede after work",
    "mga dapat malaman sa SSS, Pag-IBIG at MP2", "online shopping: paano iwasan ang gastos sa sale",
    "paano magtipid sa kuryente at tubig",
]


TALK_TOPICS = [
    "ipon muna o enjoy habang bata?", "dapat bang magpautang sa kamag-anak?", "mag-asawa: sino ang hahawak ng pera?",
    "rent o hulugan na bahay?", "magkano dapat ang padala ng anak sa magulang?", "credit card: kaibigan o kaaway?",
    "negosyo o trabaho sa abroad?", "worth it ba ang iPhone na hulugan?", "paluwagan: safe ba o hindi?",
    "dapat bang sabihin sa pamilya ang sweldo mo?", "ipon sa bangko, MP2 o alkansya?", "bonus: gastos o ipon?",
]
DISKARTE_TOPICS = [
    "pagkakakitaan gamit ang cellphone lang", "diskarte sa maliit na puhunan: ₱500 to ₱5,000",
    "paano magbenta sa kapitbahay at sa Facebook Marketplace", "sulit na diskarte sa grocery at palengke",
    "diskarte ng tindera para hindi malugi sa utang ng suki", "side hustle tuwing weekend",
    "diskarte para tumaas ang sweldo o makakuha ng promotion", "resell, rent at repair: kita sa gamit na meron ka",
    "diskarte sa pagtitipid sa pamasahe at kuryente", "pag-iipon gamit ang alkansya challenge",
]
SCENARIOS = [
    "araw ng sweldo: dumating ang sweldo at sabay-sabay ang singil, gimik at sale",
    "may kamag-anak na biglang nangungutang para sa 'emergency'",
    "may utang sa sari-sari store at hiya nang dumaan sa tindahan",
    "inalok ng kaibigan ng 'investment' na doble ang kita sa isang buwan",
    "may 11.11 / payday sale at puno ang Shopee cart",
    "dumating ang 13th month at gusto nang bumili ng bagong cellphone",
    "biglang nagkasakit ang magulang at walang emergency fund",
    "gustong magsimula ng maliit na negosyo pero ₱2,000 lang ang puhunan",
    "bagong kasal na mag-asawa na nag-aaway dahil sa pera",
    "estudyante na ubos agad ang baon bago matapos ang linggo",
    "kumpare na nag-aaya ng inuman at sabong tuwing Sabado",
    "OFW na umuwi at inaasahan ng buong angkan na may pasalubong at pautang",
    "rider na malaki ang kita kada araw pero walang naiipon",
    "tindera na hinahaluan ang pera ng negosyo at pera ng bahay",
    "birthday ng inaanak, binyag at kasal sa iisang buwan",
    "na-hook sa online lending app at lumalaki ang interes",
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
    if last and parts > 1 and getattr(cfg, "reel_style", "story") != "tips" and int(last.get("part", 1)) < int(last.get("parts", parts)):
        series_entries = [h for h in history if h.get("series") == last["series"] and h.get("format") == "reel"]
        return {
            "style": "story", "series": last["series"], "part": int(last["part"]) + 1, "parts": int(last.get("parts", parts)),
            "character": last.get("character", ""), "lesson": last.get("lesson", ""),
            "cast": last.get("cast", []), "arc": last.get("arc") or {},
            "story_so_far": [f"Part {h.get('part')}: {h.get('summary', h.get('title', ''))}" for h in series_entries],
        }
    recent = [h for h in history if h.get("format") == "reel"][-12:]
    style = getattr(cfg, "reel_style", "story")
    if style == "mix":
        style = "story" if (recent and recent[-1].get("style") == "tips") else "tips"
    if style == "tips":
        used = {h.get("lesson") for h in recent}
        kinds = ["tips", "talk", "diskarte"]
        last_kind = next((h.get("kind") for h in reversed(recent) if h.get("style") == "tips"), None)
        kind = rnd.choice([k for k in kinds if k != last_kind])
        pool = {"tips": TIP_TOPICS, "talk": TALK_TOPICS, "diskarte": DISKARTE_TOPICS}[kind]
        topic = rnd.choice([t for t in pool if t not in used] or pool)
        used_sc = {h.get("character") for h in recent}
        scenario = rnd.choice([x for x in SCENARIOS if x not in used_sc] or SCENARIOS)
        return {"style": "tips", "kind": kind, "series": "", "part": 1, "parts": 1, "character": scenario, "lesson": topic,
                "cast": [], "story_so_far": [], "arc": {}}
    used_chars = {h.get("character") for h in recent}
    used_lessons = {h.get("lesson") for h in recent}
    chars = cfg.story_characters or CHARACTERS
    lessons = cfg.story_lessons or LESSONS
    char = rnd.choice([c for c in chars if c not in used_chars] or chars)
    lesson = rnd.choice([l for l in lessons if l not in used_lessons] or lessons)
    return {"style": "story", "series": "", "part": 1, "parts": parts, "character": char, "lesson": lesson, "cast": [],
            "story_so_far": [], "arc": {}}
