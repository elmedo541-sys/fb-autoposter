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
def schema_for(fmt: str) -> dict | None:
    """Gemini schema for image/text posts. Reels get NO schema: the story schema is too big for Gemini's
    constrained decoding ("too many states"), so the reel format is described in the prompt and checked
    in clean_beats()."""
    if fmt == "reel":
        return None
    props = dict(BASE_PROPS)
    props.update(IMAGE_PROPS if fmt == "image" else {})
    return {"type": "OBJECT", "properties": props, "required": list(props)}


def _opts(values) -> str:
    return "|".join(values)


def reel_format() -> str:
    """Plain-text description of the JSON a reel needs (used instead of a schema)."""
    example = {
        "title": "Jun, OFW na walang ipon", "caption": "post text without hashtags", "hashtags": ["#KwentongPera"],
        "cast": [{"id": "jun", "gender": "male", "age": "adult", "skin": "medium", "hair": "bowl", "hat": "none",
                  "shirt": "#4A78B5"},
                 {"id": "ben", "gender": "male", "age": "adult", "skin": "dark", "hair": "curly", "hat": "none",
                  "shirt": "#3C9A64"}],
        "beats": [
            {"shot": "scene", "background": "saudi", "characters": [{"id": "jun", "expression": "sad", "pose": "stand",
             "prop": "box"}], "pill": "OFW WALANG IPON", "pill_icon": "!", "sign": "PART 1", "sign_style": "stamp",
             "narration": "Naaalala mo pa ba si Jun?", "highlight": ["Jun"]},
            {"shot": "scene", "background": "grass", "characters": [
                {"id": "jun", "expression": "worried", "pose": "stand", "prop": "none"},
                {"id": "ben", "expression": "happy", "pose": "point", "prop": "none"}],
             "speaker": "ben", "bubble": "HINDI PA HULI, JUN!", "narration": "Sabi ni Ben, hindi pa huli ang lahat.",
             "highlight": ["hindi pa huli"]},
            {"shot": "rule", "rule_number": 1, "rule_title": "MAGTABI MUNA", "rule_visual": "jar", "jar_label": "IPON",
             "jar_fill": 0.3, "big_text": "₱15,000 / BUWAN", "characters": [],
             "narration": "Rule number one, magtabi muna bago gumastos.", "highlight": ["magtabi muna"]},
            {"shot": "rule", "rule_number": 2, "rule_title": "BUDGET NG PADALA", "rule_visual": "list",
             "list_title": "BUDGET NG PADALA", "list_items": [{"label": "PAGKAIN", "amount": "₱15,000"},
                                                             {"label": "KABUUAN", "amount": "₱30,000", "total": True}],
             "characters": [], "narration": "Rule number two, may budget ang padala.", "highlight": ["budget"]},
            {"shot": "rule", "rule_number": 3, "rule_title": "MATUTONG TUMANGGI", "rule_visual": "stop",
             "big_text": "HINDI", "characters": [], "narration": "Rule number three, matutong tumanggi.",
             "highlight": ["tumanggi"]},
            {"shot": "call", "top_place": "SAUDI", "bottom_place": "PINAS", "characters": [
                {"id": "jun", "expression": "worried", "pose": "stand", "prop": "phone"},
                {"id": "ben", "expression": "happy", "pose": "stand", "prop": "phone"}],
             "speaker": "ben", "bubble": "JUN, PAUTANG NAMAN!", "narration": "Tumawag ang pinsan niya.",
             "highlight": ["tumawag"]},
            {"shot": "scene", "background": "room", "closeup": True, "characters": [
                {"id": "jun", "expression": "proud", "pose": "stand", "prop": "none"}],
             "narration": "Ang mahalaga, may natitira para sa sarili.", "highlight": ["natitira"]},
            {"shot": "ending", "characters": [{"id": "jun", "expression": "happy", "pose": "wave", "prop": "none"}],
             "sign": "ABANGAN ANG PART 2!", "sign_style": "banner",
             "narration": "I-share mo ito at i-follow para sa part two!", "highlight": ["i-share"]},
        ],
    }
    backgrounds = [b for b in cartoon.BACKGROUNDS if b not in ("wood", "red_house")]
    return "\n".join([
        "Answer with ONLY one JSON object (no markdown) shaped like this example (the example is short; "
        "your beats list must be the full story):",
        json.dumps(example, ensure_ascii=False),
        "Allowed values:",
        "- shot: scene|rule|call|ending",
        f"- background: {_opts(backgrounds)}",
        f"- expression: {_opts(cartoon.EXPRESSIONS)}; pose: {_opts(cartoon.POSES)}; prop: {_opts(cartoon.PROPS)}",
        f"- cast: gender male|female; age child|adult|old; skin {_opts(cartoon.SKINS)}; "
        f"hair {_opts(cartoon.HAIR_STYLES)}; hat {_opts(cartoon.HATS)}; shirt a hex color",
        "- pill_icon: !|₱ (₱ for money); sign_style: red|stamp|banner; rule_visual: jar|list|stop|number|none",
        "- jar_fill: 0.0-1.0; characters: 0-4 cast ids per beat (call shots: exactly 2, first is top)",
        "- Optional keys may be left out: closeup, speaker, bubble, pill, pill_icon, sign, sign_style, rule_*, "
        "jar_*, big_text, list_*, top_place, bottom_place.",
        "- narration: ONE short spoken sentence of 5-14 words per beat. highlight: 1-2 words from that sentence.",
    ])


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


def _call(model: str, api_key: str, prompt: str, schema: dict | None, timeout: int = 180) -> dict:
    config = {"temperature": 1.0, "maxOutputTokens": 32768, "responseMimeType": "application/json"}
    if schema:
        config["responseSchema"] = schema
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": config}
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
    text = text.strip()
    if text.startswith("```"):  # tolerate a markdown fence around the JSON
        text = text.strip("`").removeprefix("json").strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise WriterError(f"Gemini {model} did not return a JSON object")
    return data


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
    schema = schema_for(fmt)
    if fmt == "reel":
        prompt += "\n\n" + reel_format()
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
