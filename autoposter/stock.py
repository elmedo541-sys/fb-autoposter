"""Free stock backgrounds from Pexels (optional). Falls back to drawn backgrounds when unavailable."""
from __future__ import annotations

import random
from pathlib import Path

import requests

PHOTO_API = "https://api.pexels.com/v1/search"
VIDEO_API = "https://api.pexels.com/videos/search"


def _get(url: str, key: str, query: str) -> dict:
    r = requests.get(url, headers={"Authorization": key}, timeout=30,
                     params={"query": query, "orientation": "portrait", "per_page": 15})
    r.raise_for_status()
    return r.json()


def _download(url: str, dest: Path, max_mb: int = 60) -> Path:
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        size = 0
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                size += len(chunk)
                if size > max_mb << 20:
                    raise ValueError("stock file too large")
                f.write(chunk)
    return dest


def pick_video_file(video: dict) -> str | None:
    """Smallest portrait mp4 that is at least 720 px wide."""
    files = [f for f in video.get("video_files", [])
             if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 720
             and (f.get("height") or 0) > (f.get("width") or 0)]
    files.sort(key=lambda f: f["width"])
    return files[0]["link"] if files else None


def fetch_background(kind: str, query: str, key: str, workdir: Path, log=print) -> Path | None:
    """kind 'photo' or 'video'. Returns a local file or None (caller then draws a background)."""
    if not key:
        return None
    try:
        if kind == "video":
            vids = [v for v in _get(VIDEO_API, key, query).get("videos", []) if 6 <= (v.get("duration") or 0) <= 60]
            random.shuffle(vids)
            for v in vids:
                link = pick_video_file(v)
                if link:
                    return _download(link, workdir / "bg.mp4")
        else:
            photos = _get(PHOTO_API, key, query).get("photos", [])
            if photos:
                p = random.choice(photos)
                return _download(p["src"].get("large2x") or p["src"]["original"], workdir / "bg.jpg")
        log(f"Pexels: nothing found for '{query}', using a drawn background")
    except Exception as e:  # stock footage is a nice-to-have; never fail the post because of it
        log(f"Pexels failed ({e}); using a drawn background")
    return None
