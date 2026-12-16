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
REEL_PROPS = {
    "cast": {
        "type": "ARRAY",
        "description": "1-3 characters of the story. Keep their look the same in every scene.",
        "items": {"type": "OBJECT", "properties": {
            "id": {"type": "STRING", "description": "short id like 'ramil'"},
            "gender": {"type": "STRING", "enum": ["male", "female"]},
            "age": {"type": "STRING", "enum": ["child", "adult", "old"]},
            "skin": {"type": "STRING", "enum": list(cartoon.SKINS)},
            "hair": {"type": "STRING", "enum": list(cartoon.HAIR_STYLES)},
            "hat": {"type": "STRING", "enum": list(cartoon.HATS)},
            "shirt": {"type": "STRING", "description": "shirt color as hex like #A0414B"},
        }, "required": ["id", "gender", "age", "skin", "hair", "hat", "shirt"]},
    },
    "scenes": {
        "type": "ARRAY",
        "items": {"type": "OBJECT", "properties": {
            "background": {"type": "STRING", "enum": list(cartoon.BACKGROUNDS)},
            "characters": {"type": "ARRAY", "description": "0-2 cast members on screen", "items": {
                "type": "OBJECT", "properties": {
                    "id": STR,
                    "expression": {"type": "STRING", "enum": list(cartoon.EXPRESSIONS)},
                    "pose": {"type": "STRING", "enum": list(cartoon.POSES)},
                }, "required": ["id", "expression", "pose"]}},
            "label": {"type": "STRING", "description": "Top pill label, 2-5 words, e.g. '8 TAON SA QATAR'"},
            "label_number": {"type": "STRING", "description": "Optional 1-2 character number for the pill, or empty"},
            "caption": {"type": "STRING", "description": "1-3 big words that hit hard, e.g. '8 TAON', '₱0 IPON'"},
            "narration": {"type": "STRING", "description": "What the narrator says in this scene, 8-25 words"},
        }, "required": ["background", "characters", "label", "caption", "narration"]},
    },
}


def schema_for(fmt: str) -> dict:
    props = dict(BASE_PROPS)
    props.update(REEL_PROPS if fmt == "reel" else IMAGE_PROPS if fmt == "image" else {})
    return {"type": "OBJECT", "properties": props, "required": list(props)}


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
            f"The reel is a short animated cartoon STORY told in exactly {cfg.reel_scenes} scenes, like popular "
            "Filipino storytelling reels: a relatable person (e.g. an OFW, a vendor, a student, a lola), a problem, "
            "a turning point, and a lesson. The characters are fictional; never use real people's names.",
            "Scene 1 must hook viewers in the first 3 seconds. The last scene gives the lesson and asks to follow the Page.",
            "Narration is read aloud by a voice, so write it as natural spoken sentences, 8-25 words per scene.",
            "Pick a background that fits each scene. Each scene shows 0-2 cast members with a fitting expression and pose.",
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
        text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError) as e:
        raise WriterError(f"Gemini {model} returned no text: {json.dumps(data)[:300]}") from e
    return json.loads(text)


def _s(v) -> str:
    return str(v or "").strip()


def clean_scenes(raw: dict, cfg: PageConfig) -> tuple[list[dict], list[dict]]:
    cast = []
    for c in raw.get("cast", [])[:3]:
        cid = re.sub(r"\W", "", _s(c.get("id")).lower()) or f"c{len(cast)}"
        shirt = _s(c.get("shirt"))
        cast.append({"id": cid, "gender": _s(c.get("gender")), "age": _s(c.get("age")),
                     "skin": _s(c.get("skin")), "hair": _s(c.get("hair")), "hat": _s(c.get("hat")),
                     "shirt": shirt if re.fullmatch(r"#[0-9a-fA-F]{6}", shirt) else "#A0414B"})
    ids = {c["id"] for c in cast}
    scenes = []
    for sc in raw.get("scenes", [])[: cfg.reel_scenes]:
        narration = _s(sc.get("narration"))
        if not narration:
            continue
        chars = []
        for ch in sc.get("characters", [])[:2]:
            cid = re.sub(r"\W", "", _s(ch.get("id")).lower())
            if cid in ids and cid not in [c["id"] for c in chars]:
                chars.append({"id": cid, "expression": _s(ch.get("expression")), "pose": _s(ch.get("pose"))})
        scenes.append({
            "background": sc.get("background") if sc.get("background") in cartoon.BACKGROUNDS else "city_street",
            "characters": chars,
            "label": _s(sc.get("label"))[:40],
            "label_number": _s(sc.get("label_number"))[:2],
            "caption": _s(sc.get("caption"))[:40],
            "narration": narration,
        })
    if len(scenes) < 3:
        raise WriterError("Gemini answer has fewer than 3 reel scenes")
    return cast, scenes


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
        post["cast"], post["scenes"] = clean_scenes(raw, cfg)
    return post


def write_post(cfg: PageConfig, fmt: str, api_key: str, model: str,
               recent_titles: list[str], today: str, retries: int = 2, sleep=time.sleep) -> dict:
    """Returns a cleaned post dict. Tries the configured model, then free fallbacks."""
    prompt = build_prompt(cfg, fmt, recent_titles, today)
    schema = schema_for(fmt)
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
