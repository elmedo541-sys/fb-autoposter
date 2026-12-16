"""Free text-to-speech using Microsoft Edge's online voices (no key needed), via the edge-tts package."""
from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path

import requests

GOOGLE_TTS = "https://translate.googleapis.com/translate_tts"


def audio_seconds(path: Path) -> float:
    res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, timeout=60)
    try:
        return float(json.loads(res.stdout)["format"]["duration"])
    except (KeyError, ValueError, json.JSONDecodeError):
        return 0.0


async def _speak(text: str, voice: str, rate: str, out: Path) -> None:
    import edge_tts  # imported here so the rest works even if it is missing

    await edge_tts.Communicate(text, voice, rate=rate).save(str(out))


def _chunks(text: str, size: int = 180) -> list[str]:
    out, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > size:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return out + ([cur] if cur else [])


def google_tts(text: str, lang: str, out: Path) -> None:
    """Backup voice: Google Translate's free read-aloud voice."""
    data = b""
    for part in _chunks(text):
        r = requests.get(GOOGLE_TTS, timeout=30, params={"ie": "UTF-8", "client": "gtx", "tl": lang, "q": part},
                         headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        if not r.headers.get("content-type", "").startswith("audio"):
            raise RuntimeError("Google voice returned no audio")
        data += r.content
    out.write_bytes(data)


def _ok(out: Path) -> bool:
    return out.exists() and out.stat().st_size > 1000 and audio_seconds(out) > 0.3


def speak(text: str, voice: str, rate: str, out: Path, tries: int = 2, log=print) -> Path | None:
    """Writes an mp3 of the text: Edge voice first, Google voice as backup.
    Returns None (the scene then has music only) if both fail."""
    if not voice:
        return None
    errors = []
    for _ in range(tries):
        try:
            asyncio.run(asyncio.wait_for(_speak(text, voice, rate, out), timeout=60))
            if _ok(out):
                return out
        except Exception as e:  # network hiccups, service changes
            errors.append(f"edge: {e}")
    lang = voice.split("-")[0] or "fil"
    try:
        google_tts(text, lang, out)
        if _ok(out):
            return out
    except Exception as e:
        errors.append(f"google: {e}")
    log(f"Voice failed ({'; '.join(errors[-2:]) or 'empty audio'}); this scene will have no voice")
    return None
