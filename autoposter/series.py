"""Plans the next reel: continue the current story series (Part 2, Part 3...) or start a new one with
a different kind of person and a different money lesson, so the Page does not repeat itself."""
from __future__ import annotations

import random

from . import insights
from .config import REEL_KINDS, PageConfig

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
INSPIRE_PEOPLE = [
    "tindera ng gulay na nagpapaaral ng mga anak", "janitor na nag-aaral sa gabi", "delivery rider na may sakit ang nanay",
    "tatay na nawalan ng trabaho sa pabrika", "single mom na naglalabada", "construction worker na gustong maging foreman",
    "working student sa karinderya", "magsasaka na nasalanta ng bagyo ang ani", "OFW na umuwi nang walang ipon",
    "tricycle driver na apat ang anak", "guro sa malayong barangay", "lola na nagtitinda ng kakanin",
    "panganay na huminto sa pag-aaral para sa mga kapatid", "mangingisda na sira ang bangka",
    "security guard na nagre-review para sa board exam", "PWD na nagsimula ng maliit na pagawaan",
    "mag-asawang nalugi ang unang negosyo", "kasambahay na nangangarap ng sariling tindahan",
]
INSPIRE_THEMES = [
    "bumangon pagkatapos malugi", "hindi hadlang ang edad para magsimula ulit", "sakripisyo ng magulang para sa pamilya",
    "pagtatapos ng pag-aaral kahit mahirap", "maliit na hakbang araw-araw", "pagtutulungan ng pamilya at kapitbahay",
    "pagiging tapat kahit gipit", "hindi pagsuko sa sunod-sunod na pagtanggi", "pagpapatawad at bagong simula",
    "tiyaga at disiplina kaysa swerte", "pagtanaw ng utang na loob sa taong tumulong",
    "paglaban sa hiya at sa sinasabi ng iba",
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


def plan_next(history: list[dict], cfg: PageConfig, rnd: random.Random | None = None,
              kind: str | None = None) -> dict:
    """kind forces one kind of tips-style reel (inspire, tips, talk, diskarte)."""
    rnd = rnd or random.Random()
    parts = max(1, cfg.series_parts)
    last = last_series_entry(history)
    if not kind and last and parts > 1 and getattr(cfg, "reel_style", "story") != "tips" and int(last.get("part", 1)) < int(last.get("parts", parts)):
        series_entries = [h for h in history if h.get("series") == last["series"] and h.get("format") == "reel"]
        return {
            "style": "story", "series": last["series"], "part": int(last["part"]) + 1, "parts": int(last.get("parts", parts)),
            "character": last.get("character", ""), "lesson": last.get("lesson", ""),
            "cast": last.get("cast", []), "arc": last.get("arc") or {},
            "story_so_far": [f"Part {h.get('part')}: {h.get('summary', h.get('title', ''))}" for h in series_entries],
        }
    def pick(options: list[str], used: set, key: str) -> str:
        opts = [o for o in options if o not in used] or list(options)
        return rnd.choices(opts, insights.weights(history, key, opts) if getattr(cfg, "learn", True) else None)[0]

    recent = [h for h in history if h.get("format") == "reel"][-12:]
    style = "tips" if kind else getattr(cfg, "reel_style", "story")
    if style == "mix":
        style = "story" if (recent and recent[-1].get("style") == "tips") else "tips"
    if style == "tips":
        used = {h.get("lesson") for h in recent}
        kinds = [kind] if kind else list(getattr(cfg, "reel_kinds", None) or REEL_KINDS)
        last_kind = next((h.get("kind") for h in reversed(recent) if h.get("style") == "tips"), None)
        main = next((k for k in kinds if len(set(kinds)) > 1 and kinds.count(k) * 2 >= len(kinds)), None)
        if main and main != last_kind:  # a kind listed for half of the slots comes every second reel
            kind = main
        else:
            kind = pick(kinds, {last_kind}, "kind")
        pool = {"inspire": INSPIRE_THEMES, "tips": TIP_TOPICS, "talk": TALK_TOPICS, "diskarte": DISKARTE_TOPICS}[kind]
        topic = pick(pool, used, "lesson")
        scenes = INSPIRE_PEOPLE if kind == "inspire" else SCENARIOS
        used_sc = {h.get("character") for h in recent}
        scenario = pick(scenes, used_sc, "character")
        return {"style": "tips", "kind": kind, "series": "", "part": 1, "parts": 1, "character": scenario, "lesson": topic,
                "cast": [], "story_so_far": [], "arc": {}}
    used_chars = {h.get("character") for h in recent}
    used_lessons = {h.get("lesson") for h in recent}
    chars = cfg.story_characters or CHARACTERS
    lessons = cfg.story_lessons or LESSONS
    char = pick(chars, used_chars, "character")
    lesson = pick(lessons, used_lessons, "lesson")
    return {"style": "story", "series": "", "part": 1, "parts": parts, "character": char, "lesson": lesson, "cast": [],
            "story_so_far": [], "arc": {}}
