"""Loads page.yaml (what the Page is about) and secrets from the environment."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ("text", "image", "reel")


class ConfigError(Exception):
    pass


REEL_KINDS = ("inspire", "tips", "talk", "diskarte")


@dataclass
class PageConfig:
    page_name: str
    topic: str
    language: str = "Bisaya (Cebuano)"
    tone: str = "friendly and engaging"
    audience: str = "Filipino Facebook users"
    content_ideas: list[str] = field(default_factory=list)
    story_list: list[str] = field(default_factory=list)
    avoid: list[str] = field(default_factory=list)
    call_to_action: str = ""
    max_hashtags: int = 5
    always_hashtags: list = field(default_factory=list)   # added to every post, exactly as written
    formats: list[str] = field(default_factory=lambda: ["image", "reel", "text"])
    post_times: list = field(default_factory=list)   # Philippine time, e.g. ["09:00"]; empty = post when the run starts
    learn: bool = True             # give topics that got more views a bigger chance
    reel_beats: int = 26
    voice: str = "fil-PH-AngeloNeural"   # free Microsoft Edge voice (male); fil-PH-BlessicaNeural = female
    voice_rate: str = "+0%"
    render_style: str = "3d"             # 3d = blocky 3D people in 3D rooms, 2d = flat cartoon
    reel_style: str = "tips"             # tips = money tips with skits, story = story series, mix = both
    reel_kinds: list = field(default_factory=lambda: list(REEL_KINDS))   # rotation used by reel_style "tips"
    char_style: str = "stick"            # stick = barangay style (thin arms/legs), round = old round heads
    voice_pitch: str = "-4Hz"            # a bit deeper = storyteller voice
    music_volume: float = 0.3
    series_parts: int = 3          # each story is told in this many parts (1 = complete story each time)
    story_characters: list[str] = field(default_factory=list)   # empty = built-in list (series.py)
    story_lessons: list[str] = field(default_factory=list)      # empty = built-in list (series.py)
    tiktok: str = "off"            # off | inbox (draft in TikTok inbox) | direct (public post, needs TikTok audit)
    tiktok_ai_label: bool = True   # mark TikTok videos as AI-generated
    # old settings from earlier versions, still accepted so an old page.yaml keeps working
    reel_scenes: int | None = None
    reel_slides: int | None = None
    seconds_per_slide: float | None = None
    colors: list[str] = field(default_factory=lambda: ["#0F172A", "#1E3A8A", "#F59E0B"])


@dataclass
class Secrets:
    gemini_api_key: str
    gemini_model: str
    fb_page_id: str
    fb_page_token: str
    pexels_api_key: str
    graph_version: str


def load_page_config(path: Path | None = None) -> PageConfig:
    path = path or ROOT / "page.yaml"
    if not path.exists():
        raise ConfigError(f"Missing {path}. Copy page.example.yaml to page.yaml and edit it.")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for key in ("page_name", "topic"):
        if not str(data.get(key, "")).strip():
            raise ConfigError(f"page.yaml: '{key}' is required")
    known = PageConfig.__dataclass_fields__
    unknown = set(data) - set(known)
    if unknown:
        raise ConfigError(f"page.yaml: unknown setting(s): {', '.join(sorted(unknown))}")
    cfg = PageConfig(**data)
    bad = [f for f in cfg.formats if f not in FORMATS]
    if bad or not cfg.formats:
        raise ConfigError(f"page.yaml: formats must be a list using only {FORMATS}")
    if any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(t)) for t in cfg.post_times):
        raise ConfigError('page.yaml: post_times must look like ["09:00", "18:00"] (24-hour time, with quotes)')
    if not 1 <= cfg.series_parts <= 5:
        raise ConfigError("page.yaml: series_parts must be 1-5")
    if cfg.tiktok not in ("off", "inbox", "direct"):
        raise ConfigError("page.yaml: tiktok must be off, inbox or direct")
    if not 8 <= cfg.reel_beats <= 45:
        raise ConfigError("page.yaml: reel_beats must be 8-45")
    if not re.fullmatch(r"[+-]\d{1,2}Hz", str(cfg.voice_pitch)):
        raise ConfigError('page.yaml: voice_pitch must look like "-4Hz" or "+0Hz"')
    if cfg.render_style not in ("3d", "2d"):
        raise ConfigError('page.yaml: render_style must be "3d" or "2d"')
    if cfg.reel_style not in ("tips", "story", "mix"):
        raise ConfigError('page.yaml: reel_style must be "tips", "story" or "mix"')
    if not cfg.reel_kinds or any(k not in REEL_KINDS for k in cfg.reel_kinds):
        raise ConfigError(f"page.yaml: reel_kinds must be a list using only {REEL_KINDS}")
    if cfg.char_style not in ("stick", "round"):
        raise ConfigError('page.yaml: char_style must be "stick" or "round"')
    if not 0 <= cfg.music_volume <= 1:
        raise ConfigError("page.yaml: music_volume must be between 0 and 1")
    return cfg


def load_secrets(require_facebook: bool = True) -> Secrets:
    env = os.environ
    s = Secrets(
        gemini_api_key=env.get("GEMINI_API_KEY", "").strip(),
        gemini_model=env.get("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite",
        fb_page_id=env.get("FB_PAGE_ID", "").strip(),
        fb_page_token=env.get("FB_PAGE_TOKEN", "").strip(),
        pexels_api_key=env.get("PEXELS_API_KEY", "").strip(),
        graph_version=env.get("FB_GRAPH_VERSION", "").strip() or "v24.0",
    )
    missing = ["GEMINI_API_KEY"] if not s.gemini_api_key else []
    if require_facebook:
        missing += [n for n, v in (("FB_PAGE_ID", s.fb_page_id), ("FB_PAGE_TOKEN", s.fb_page_token)) if not v]
    if missing:
        raise ConfigError("Missing secret(s): " + ", ".join(missing))
    return s
