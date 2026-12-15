"""Asks Gemini (free tier) to write today's post as structured JSON."""
from __future__ import annotations

import json
import time

import requests

from .config import PageConfig

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
FALLBACK_MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite")

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING", "description": "Short internal title of today's idea (for avoiding repeats)"},
        "caption": {"type": "STRING", "description": "The Facebook post text, without hashtags"},
        "hashtags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "headline": {"type": "STRING", "description": "Big text for the image, max 12 words"},
        "subtext": {"type": "STRING", "description": "Small text under the headline, max 20 words"},
        "slides": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Reel slides, each max 18 words, first one is a hook",
        },
        "background_query": {"type": "STRING", "description": "2-4 English words to search stock footage"},
    },
    "required": ["title", "caption", "hashtags", "headline", "subtext", "slides", "background_query"],
}


class WriterError(Exception):
    pass


def pick_story(cfg: PageConfig, recent_titles: list[str]) -> str:
    """Next story from story_list that was not used recently (keeps the Page grounded in real folklore)."""
    used = " | ".join(recent_titles).lower()
    for story in cfg.story_list:
        if story.lower() not in used:
            return story
    return ""


def build_prompt(cfg: PageConfig, fmt: str, recent_titles: list[str], today: str) -> str:
    lines = [
        f"You run the Facebook Page \"{cfg.page_name}\". Topic of the Page: {cfg.topic}.",
        f"Audience: {cfg.audience}. Tone: {cfg.tone}.",
        f"Write ALL post text (caption, headline, subtext, slides) in {cfg.language}. Hashtags may mix languages.",
        f"Today is {today}. Today's post format is: {fmt}.",
        "Write one original, useful or entertaining post that real people would want to react to, comment on or share.",
        "No fake news, no invented statistics, no medical/financial promises, no engagement bait like 'type amen'.",
        "If you tell a legend, myth or folk story, retell one that really exists in Philippine folklore, "
        "say where it comes from (region or ethnic group) when known, and present it as a legend, not as fact.",
        "Emojis are fine in the caption, but NOT in headline, subtext or slides (they cannot be drawn).",
        "Write peso amounts with the ₱ sign.",
        f"Use at most {cfg.max_hashtags} hashtags, each starting with #.",
        f"Reel slides: exactly {cfg.reel_slides}; slide 1 is a hook, the last one is a short call to action.",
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


def _call(model: str, api_key: str, prompt: str, timeout: int = 90) -> dict:
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 1.0,
            "responseMimeType": "application/json",
            "responseSchema": SCHEMA,
        },
    }
    r = requests.post(API.format(model=model), json=body, timeout=timeout,
                      headers={"x-goog-api-key": api_key})
    if r.status_code != 200:
        raise WriterError(f"Gemini {model} HTTP {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as e:
        raise WriterError(f"Gemini {model} returned no text: {json.dumps(data)[:300]}") from e
    return json.loads(text)


def clean_post(raw: dict, cfg: PageConfig) -> dict:
    tags = []
    for t in raw.get("hashtags", []):
        t = "#" + "".join(ch for ch in str(t).strip().lstrip("#") if ch.isalnum() or ch == "_")
        if len(t) > 1 and t.lower() not in [x.lower() for x in tags]:
            tags.append(t)
    slides = [str(s).strip() for s in raw.get("slides", []) if str(s).strip()][: cfg.reel_slides]
    post = {
        "title": str(raw.get("title", "")).strip(),
        "caption": str(raw.get("caption", "")).strip(),
        "hashtags": tags[: cfg.max_hashtags],
        "headline": str(raw.get("headline", "")).strip(),
        "subtext": str(raw.get("subtext", "")).strip(),
        "slides": slides,
        "background_query": str(raw.get("background_query", "")).strip() or cfg.topic,
    }
    for key in ("title", "caption", "headline"):
        if not post[key]:
            raise WriterError(f"Gemini answer is missing '{key}'")
    if len(post["slides"]) < 2:
        raise WriterError("Gemini answer has fewer than 2 reel slides")
    return post


def write_post(cfg: PageConfig, fmt: str, api_key: str, model: str,
               recent_titles: list[str], today: str, retries: int = 2, sleep=time.sleep) -> dict:
    """Returns a cleaned post dict. Tries the configured model, then free fallbacks."""
    prompt = build_prompt(cfg, fmt, recent_titles, today)
    models = [model] + [m for m in FALLBACK_MODELS if m != model]
    errors = []
    for m in models:
        for attempt in range(retries + 1):
            try:
                return clean_post(_call(m, api_key, prompt), cfg)
            except (WriterError, json.JSONDecodeError, requests.RequestException) as e:
                errors.append(str(e))
                if "API_KEY_INVALID" in str(e) or "API key not valid" in str(e):
                    raise WriterError("GEMINI_API_KEY is not valid. Make a new key at https://aistudio.google.com/apikey") from e
                if " HTTP 4" in str(e) and " HTTP 429" not in str(e):
                    break  # bad key / unknown model: retrying the same model will not help
                if attempt < retries:
                    sleep(5 * (attempt + 1))
    raise WriterError("Could not write a post:\n" + "\n".join(errors[-4:]))


def full_caption(post: dict) -> str:
    tags = " ".join(post["hashtags"])
    return post["caption"] + ("\n\n" + tags if tags else "")
