"""Asks Gemini (free tier) to write today's post as structured JSON."""
from __future__ import annotations

import json
import re
import time

import requests

from . import cartoon
from .config import PageConfig

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-3.5-flash")

STR = {"type": "STRING"}
BASE_PROPS = {
    "title": {"type": "STRING", "description": "Short internal title of today's idea (for avoiding repeats)"},
    "caption": {"type": "STRING", "description": "The Facebook post text, without hashtags"},
    "hashtags": {"type": "ARRAY", "items": STR},
}
IMAGE_PROPS = {
    "headline": {"type": "STRING", "description": "Big text for the image, max 12 words"},
    "subtext": {"type": "STRING", "description": "Small text under the headline, max 20 words"},
    "background_query": {"type": "STRING", "description": "2-4 English words to search a stock photo"},
}
CHAR_ON_SCREEN = {"type": "OBJECT", "properties": {
    "id": STR,
    "expression": {"type": "STRING", "enum": list(cartoon.EXPRESSIONS)},
    "pose": {"type": "STRING", "enum": list(cartoon.POSES)},
    "prop": {"type": "STRING", "enum": list(cartoon.PROPS)},
}, "required": ["id", "expression", "pose", "prop"]}

REEL_PROPS = {
    "cast": {
        "type": "ARRAY",
        "description": "2-4 characters. Their look stays the same in every beat.",
        "items": {"type": "OBJECT", "properties": {
            "id": {"type": "STRING", "description": "the character's first name in lowercase, e.g. 'jun'"},
            "gender": {"type": "STRING", "enum": ["male", "female"]},
            "age": {"type": "STRING", "enum": ["child", "adult", "old"]},
            "skin": {"type": "STRING", "enum": list(cartoon.SKINS)},
            "hair": {"type": "STRING", "enum": list(cartoon.HAIR_STYLES)},
            "hat": {"type": "STRING", "enum": list(cartoon.HATS)},
            "shirt": {"type": "STRING", "description": "shirt color as hex, e.g. #4A78B5 blue, #3C9A64 green, #E58FB0 pink, #C8504A red"},
        }, "required": ["id", "gender", "age", "skin", "hair", "hat", "shirt"]},
    },
    "beats": {
        "type": "ARRAY",
        "description": "The story, one short shot per narration sentence",
        "items": {"type": "OBJECT", "properties": {
            "shot": {"type": "STRING", "enum": ["scene", "rule", "call", "ending"]},
            "background": {"type": "STRING", "enum": [b for b in cartoon.BACKGROUNDS if b not in ("wood", "red_house")]},
            "characters": {"type": "ARRAY", "items": CHAR_ON_SCREEN, "description": "0-4 cast members on screen"},
            "closeup": {"type": "BOOLEAN", "description": "one big character for an emotional line"},
            "speaker": {"type": "STRING", "description": "id of the character whose mouth moves and who owns the bubble"},
            "bubble": {"type": "STRING", "description": "speech bubble text, max 6 words, or empty"},
            "pill": {"type": "STRING", "description": "small top label, 2-5 words, e.g. 'OFW WALANG IPON', 'EDAD: 45', 'IPON NI JUN: ₱61,000'"},
            "pill_icon": {"type": "STRING", "enum": ["!", "₱"]},
            "sign": {"type": "STRING", "description": "optional sign text, e.g. '1 BUWAN LANG SA PINAS', 'WELCOME HOME, JUN!'"},
            "sign_style": {"type": "STRING", "enum": ["red", "stamp", "banner"]},
            "rule_number": {"type": "INTEGER"},
            "rule_title": {"type": "STRING", "description": "rule name, 2-4 words, e.g. 'MAGTABI MUNA'"},
            "rule_visual": {"type": "STRING", "enum": ["jar", "list", "stop", "number", "none"]},
            "jar_label": STR,
            "jar_fill": {"type": "NUMBER", "description": "0.0-1.0 how full the savings jar is"},
            "big_text": {"type": "STRING", "description": "big amount like '₱15,000 / BUWAN' (jar/number) or the word on the stop sign"},
            "list_title": STR,
            "list_items": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "label": STR, "amount": STR, "total": {"type": "BOOLEAN"}}, "required": ["label", "amount"]}},
            "top_place": {"type": "STRING", "description": "call shot: place of the first character, e.g. 'SAUDI'"},
            "bottom_place": {"type": "STRING", "description": "call shot: place of the second character, e.g. 'PINAS'"},
            "narration": {"type": "STRING", "description": "ONE short spoken sentence, 5-14 words. Never two sentences."},
            "highlight": {"type": "ARRAY", "items": STR, "description": "1-2 key words from the narration shown in yellow"},
        }, "required": ["shot", "characters", "narration", "highlight"]},
    },
}


def schema_for(fmt: str, beats: int = 26) -> dict:
    props = dict(BASE_PROPS)
    props.update(REEL_PROPS if fmt == "reel" else IMAGE_PROPS if fmt == "image" else {})
    if fmt == "reel":
        props["beats"] = dict(props["beats"], minItems=max(8, beats - 4), maxItems=beats + 8)
    return {"type": "OBJECT", "properties": props, "required": list(props)}


def min_beats(cfg: PageConfig) -> int:
    return max(8, int(cfg.reel_beats * 0.7))


class WriterError(Exception):
    pass


def pick_story(cfg: PageConfig, recent_titles: list[str]) -> str:
    """Next subject from story_list that was not used recently."""
    used = " | ".join(recent_titles).lower()
    for story in cfg.story_list:
        if story.lower() not in used:
            return story
    return ""


def build_prompt(cfg: PageConfig, fmt: str, recent_titles: list[str], today: str) -> str:
    lines = [
        f"You run the Facebook Page \"{cfg.page_name}\". Topic of the Page: {cfg.topic}.",
        f"Audience: {cfg.audience}. Tone: {cfg.tone}.",
        f"Write ALL post text (caption, headline, labels, captions, narration) in {cfg.language}. Hashtags may mix languages.",
        f"Today is {today}. Today's post format is: {fmt}.",
        "Write one original, useful or entertaining post that real people would want to react to, comment on or share.",
        "No fake news, no invented statistics, no medical/financial promises, no engagement bait like 'type amen'.",
        "If you tell a legend, myth or folk story, retell one that really exists in Philippine folklore, "
        "say where it comes from (region or ethnic group) when known, and present it as a legend, not as fact.",
        "Emojis are fine in the caption, but NOT in on-screen text (headline, subtext, labels, captions, narration).",
        "Write peso amounts with the ₱ sign.",
        f"Use at most {cfg.max_hashtags} hashtags, each starting with #.",
    ]
    if fmt == "reel":
        lines += [
            f"The reel is an animated cartoon STORY of {cfg.reel_beats} beats (60-100 seconds; you MUST write all "
            f"{cfg.reel_beats} beats and finish the whole story through the ENDING), told by one "
            "narrator, in the style of viral Filipino 'kwentong pera' reels. Each beat is ONE short spoken sentence "
            "with one simple shot. The characters are fictional ordinary Filipinos with first names (never real people).",
            "Follow this story flow:",
            "1. HOOK (1-2 beats): a striking question or line that makes people stop scrolling. Use a pill naming the "
            "story (e.g. 'OFW WALANG IPON') and, if it is a series, a stamp sign like 'PART 1'.",
            "2. SETUP (2-4 beats): who the main character is (pill with age like 'EDAD: 45'), job, how many years, the situation.",
            "3. PAIN (2-4 beats): the emotional low point (e.g. leaving with no one to see him off, sick child, zero savings).",
            "4. TURNING POINT (2-3 beats): a friend or mentor speaks in speech bubbles and promises 3 things to change.",
            "5. THREE RULES (6-9 beats): 'rule' shots RULE #1, #2, #3 with a rule_title and visuals: a savings jar that "
            "fills up (jar_fill rising across beats, big_text like '₱15,000 / BUWAN'), a budget list with realistic peso "
            "amounts and a total row, and a 'stop' sign (e.g. HINDI) for saying no. Repeat the same rule for 2-3 beats "
            "when explaining it, increasing jar_fill or adding list items.",
            "6. TEST (3-5 beats): someone asks for money (use 'call' shots with top_place/bottom_place and bubbles); the "
            "character says no kindly.",
            "7. RESULT (3-4 beats): savings grow (pill like 'IPON NI JUN: ₱900,000'), a small business, homecoming "
            "(airport_arrival with banner sign 'WELCOME HOME, JUN!'), family happy.",
            "8. LESSON (1-2 beats): one memorable line, closeup.",
            "9. ENDING (1-2 beats): shot 'ending' asking to share and follow the Page; may tease the next part.",
            "Narration: natural spoken sentences that a voice reads aloud, punchy and emotional, no stage directions. "
            "Keep peso amounts realistic. Use the same character ids from cast everywhere.",
            "Pick backgrounds that fit: saudi for the Middle East, airport_departure/airport_arrival, room for inside the "
            "house, block_house for an unfinished house, karinderya/sari_sari/market for business, grass for outdoors.",
        ]
    if cfg.call_to_action:
        lines.append(f"End the caption with this call to action, adapted naturally: {cfg.call_to_action}")
    if cfg.content_ideas:
        lines.append("Good kinds of content for this Page: " + "; ".join(cfg.content_ideas))
    if cfg.avoid:
        lines.append("Never write about: " + "; ".join(cfg.avoid))
    story = pick_story(cfg, recent_titles)
    if story:
        lines.append(f"Today's subject: {story}. Put this exact name in the title.")
    if recent_titles:
        lines.append("Do NOT repeat these recent ideas: " + "; ".join(recent_titles[-40:]))
    return "\n".join(lines)


def _call(model: str, api_key: str, prompt: str, schema: dict, timeout: int = 120) -> dict:
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 1.0,
            "maxOutputTokens": 32768,
            "responseMimeType": "application/json",
            "responseSchema": schema,
        },
    }
    r = requests.post(API.format(model=model), json=body, timeout=timeout,
                      headers={"x-goog-api-key": api_key})
    if r.status_code != 200:
        raise WriterError(f"Gemini {model} HTTP {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        cand = data["candidates"][0]
        text = "".join(p.get("text", "") for p in cand["content"]["parts"])
    except (KeyError, IndexError) as e:
        raise WriterError(f"Gemini {model} returned no text: {json.dumps(data)[:300]}") from e
    if cand.get("finishReason") not in (None, "STOP"):
        raise WriterError(f"Gemini {model} stopped early ({cand.get('finishReason')})")
    return json.loads(text)


def _s(v) -> str:
    return str(v or "").strip()


SHOTS = ("scene", "rule", "call", "ending")


def _choice(v, options, default):
    return v if v in options else default


def clean_beats(raw: dict, cfg: PageConfig) -> tuple[list[dict], list[dict]]:
    cast = []
    for c in raw.get("cast", [])[:5]:
        cid = re.sub(r"\W", "", _s(c.get("id")).lower()) or f"c{len(cast)}"
        shirt = _s(c.get("shirt"))
        cast.append({"id": cid, "gender": _s(c.get("gender")), "age": _s(c.get("age")),
                     "skin": _s(c.get("skin")), "hair": _s(c.get("hair")), "hat": _s(c.get("hat")),
                     "shirt": shirt if re.fullmatch(r"#[0-9a-fA-F]{6}", shirt) else "#4A78B5"})
    ids = {c["id"] for c in cast}
    beats = []
    for b in raw.get("beats", [])[:45]:
        narration = _s(b.get("narration"))
        if not narration:
            continue
        chars = []
        for ch in b.get("characters", [])[:4]:
            cid = re.sub(r"\W", "", _s(ch.get("id")).lower())
            if cid in ids and cid not in [c["id"] for c in chars]:
                chars.append({"id": cid, "expression": _choice(ch.get("expression"), cartoon.EXPRESSIONS, "neutral"),
                              "pose": _choice(ch.get("pose"), cartoon.POSES, "stand"),
                              "prop": _choice(ch.get("prop"), cartoon.PROPS, "none")})
        items = []
        for it in (b.get("list_items") or [])[:7]:
            if _s(it.get("label")):
                items.append({"label": _s(it.get("label"))[:28], "amount": _s(it.get("amount"))[:14],
                              "total": bool(it.get("total"))})
        try:
            fill = float(b.get("jar_fill") or 0.5)
        except (TypeError, ValueError):
            fill = 0.5
        try:
            rule_no = int(b.get("rule_number") or 1)
        except (TypeError, ValueError):
            rule_no = 1
        beats.append({
            "shot": _choice(b.get("shot"), SHOTS, "scene"),
            "background": _choice(b.get("background"), cartoon.BACKGROUNDS, "grass"),
            "characters": chars,
            "closeup": bool(b.get("closeup")) and len(chars) == 1,
            "speaker": re.sub(r"\W", "", _s(b.get("speaker")).lower()),
            "bubble": _s(b.get("bubble"))[:60],
            "pill": _s(b.get("pill"))[:36],
            "pill_icon": _choice(b.get("pill_icon"), ("!", "₱"), "!"),
            "sign": _s(b.get("sign"))[:36],
            "sign_style": _choice(b.get("sign_style"), ("red", "stamp", "banner"), "red"),
            "rule_number": max(1, min(rule_no, 9)),
            "rule_title": _s(b.get("rule_title"))[:28],
            "rule_visual": _choice(b.get("rule_visual"), ("jar", "list", "stop", "number", "none"), "none"),
            "jar_label": _s(b.get("jar_label"))[:10] or "IPON",
            "jar_fill": max(0.0, min(1.0, fill)),
            "big_text": _s(b.get("big_text"))[:24],
            "list_title": _s(b.get("list_title"))[:30],
            "list_items": items,
            "top_place": _s(b.get("top_place"))[:16],
            "bottom_place": _s(b.get("bottom_place"))[:16],
            "narration": narration,
            "highlight": [_s(h) for h in (b.get("highlight") or [])[:3] if _s(h)],
        })
    beats = [part for b in beats for part in split_long_beat(b)]
    if len(beats) < min_beats(cfg):
        raise WriterError(f"Gemini story is too short ({len(beats)} beats, need {min_beats(cfg)}+)")
    if not any(b["shot"] == "rule" for b in beats):
        raise WriterError("Gemini story has no RULE part")
    if beats[-1]["shot"] != "ending":
        beats.append(ending_beat(cfg, cast))
    return cast, beats


def split_long_beat(beat: dict, max_words: int = 18) -> list[dict]:
    """One sentence per shot keeps captions and pictures moving; long narration is split into sentences."""
    words = beat["narration"].split()
    if len(words) <= max_words:
        return [beat]
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", beat["narration"]) if x.strip()]
    parts: list[str] = []
    for sent in sentences:
        sw = sent.split()
        while len(sw) > max_words:  # a very long sentence: cut at a comma near the middle, else in half
            cut = next((i + 1 for i in range(len(sw) // 3, 2 * len(sw) // 3) if sw[i].endswith(",")), len(sw) // 2)
            parts.append(" ".join(sw[:cut]))
            sw = sw[cut:]
        parts.append(" ".join(sw))
    out = []
    for i, text in enumerate(parts):
        b = dict(beat, narration=text)
        if i > 0:  # keep the picture, drop things that should only pop once
            b.update(bubble="" if beat["shot"] != "call" else beat["bubble"], sign="" if beat["sign_style"] == "stamp" else beat["sign"])
        out.append(b)
    return out


def ending_beat(cfg: PageConfig, cast: list[dict]) -> dict:
    chars = [{"id": c["id"], "expression": "happy", "pose": "wave", "prop": "none"} for c in cast[:2]]
    cta = cfg.call_to_action or "I-share at i-follow ang page para sa susunod na kwento"
    return {"shot": "ending", "background": "grass", "characters": chars, "closeup": False, "speaker": "",
            "bubble": "", "pill": "", "pill_icon": "!", "sign": "", "sign_style": "banner", "rule_number": 1,
            "rule_title": "", "rule_visual": "none", "jar_label": "IPON", "jar_fill": 0.5, "big_text": "",
            "list_title": "", "list_items": [], "top_place": "", "bottom_place": "",
            "narration": cta.rstrip(".!") + "!", "highlight": ["i-share", "i-follow"]}


def clean_post(raw: dict, cfg: PageConfig, fmt: str = "image") -> dict:
    tags = []
    for t in raw.get("hashtags", []):
        t = "#" + "".join(ch for ch in _s(t).lstrip("#") if ch.isalnum() or ch == "_")
        if len(t) > 1 and t.lower() not in [x.lower() for x in tags]:
            tags.append(t)
    post = {
        "title": _s(raw.get("title")),
        "caption": _s(raw.get("caption")),
        "hashtags": tags[: cfg.max_hashtags],
    }
    for key in ("title", "caption"):
        if not post[key]:
            raise WriterError(f"Gemini answer is missing '{key}'")
    if fmt == "image":
        post.update(headline=_s(raw.get("headline")), subtext=_s(raw.get("subtext")),
                    background_query=_s(raw.get("background_query")) or cfg.topic)
        if not post["headline"]:
            raise WriterError("Gemini answer is missing 'headline'")
    elif fmt == "reel":
        post["cast"], post["beats"] = clean_beats(raw, cfg)
    return post


def write_post(cfg: PageConfig, fmt: str, api_key: str, model: str,
               recent_titles: list[str], today: str, retries: int = 2, sleep=time.sleep) -> dict:
    """Returns a cleaned post dict. Tries the configured model, then free fallbacks."""
    prompt = build_prompt(cfg, fmt, recent_titles, today)
    schema = schema_for(fmt, cfg.reel_beats)
    models = [model] + [m for m in FALLBACK_MODELS if m != model]
    errors = []
    for m in models:
        for attempt in range(retries + 1):
            try:
                return clean_post(_call(m, api_key, prompt, schema), cfg, fmt)
            except (WriterError, json.JSONDecodeError, requests.RequestException) as e:
                errors.append(str(e))
                if "API_KEY_INVALID" in str(e) or "API key not valid" in str(e):
                    raise WriterError("GEMINI_API_KEY is not valid. Make a new key at https://aistudio.google.com/apikey") from e
                if " HTTP 4" in str(e) and " HTTP 429" not in str(e):
                    break  # unknown/retired model etc.: retrying the same model will not help
                if attempt < retries:
                    sleep(5 * (attempt + 1))
    raise WriterError("Could not write a post:\n" + "\n".join(errors[-4:]))


def full_caption(post: dict) -> str:
    tags = " ".join(post["hashtags"])
    return post["caption"] + ("\n\n" + tags if tags else "")
