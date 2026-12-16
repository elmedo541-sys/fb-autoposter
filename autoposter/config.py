"""Loads page.yaml (what the Page is about) and secrets from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ("text", "image", "reel")


class ConfigError(Exception):
    pass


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
    formats: list[str] = field(default_factory=lambda: ["image", "reel", "text"])
    reel_scenes: int = 6
    voice: str = "fil-PH-BlessicaNeural"   # free Microsoft Edge voice; fil-PH-AngeloNeural = male
    voice_rate: str = "+0%"
    music_volume: float = 0.12
    # old settings from version 1, still accepted so an old page.yaml keeps working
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
    if "reel_scenes" not in data and cfg.reel_slides:
        cfg.reel_scenes = cfg.reel_slides + 1
    if not 3 <= cfg.reel_scenes <= 10:
        raise ConfigError("page.yaml: reel_scenes must be 3-10")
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
