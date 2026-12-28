"""Free text-to-speech using Microsoft Edge's online voices (no key needed), via the edge-tts package."""
from __future__ import annotations

import asyncio
import re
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


def for_speech(text: str) -> str:
    """What the narrator reads: peso signs and symbols said the Filipino way, no emoji or quotes."""
    t = re.sub(r"(?:₱|PHP\s?|Php\s?)\s?(\d[\d,]*(?:\.\d+)?)(?:\s?([kK])\b)?",
               lambda m: m.group(1) + ("000" if m.group(2) else "") + " piso", text)
    t = re.sub(r"(\d)\s?%", r"\1 porsyento", t)
    t = t.replace("&", " at ").replace("/", " kada ")
    t = re.sub(r"[\"“”*#_~]|[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", t)
    t = re.sub(r"\s+([,.!?])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


async def _speak(text: str, voice: str, rate: str, out: Path, pitch: str = "+0Hz") -> None:
    """Saves the mp3 and, next to it, the start time of every spoken word (for synced captions)."""
    import edge_tts  # imported here so the rest works even if it is missing

    words, audio = [], bytearray()
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:  # older edge-tts sends word timings by default
        comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
        elif chunk["type"] == "WordBoundary":
            words.append([chunk["offset"] / 1e7, chunk["text"]])
    out.write_bytes(bytes(audio))
    word_times_path(out).write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")


def word_times_path(audio: Path) -> Path:
    return audio.with_suffix(".words.json")


def word_times(audio: Path) -> list[tuple[float, str]]:
    p = word_times_path(audio)
    try:
        return [(float(t), str(w)) for t, w in json.loads(p.read_text(encoding="utf-8"))]
    except (OSError, ValueError, TypeError):
        return []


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


def trim_end_silence(path: Path) -> None:
    """The voice service adds about a second of silence at the end; remove it so beats flow."""
    tmp = path.with_suffix(".trim.mp3")
    res = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-af",
                          "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse",
                          "-c:a", "libmp3lame", "-q:a", "3", str(tmp)], capture_output=True, timeout=120)
    if res.returncode == 0 and tmp.exists() and audio_seconds(tmp) > 0.3:
        tmp.replace(path)
    else:
        tmp.unlink(missing_ok=True)


def _ok(out: Path) -> bool:
    return out.exists() and out.stat().st_size > 1000 and audio_seconds(out) > 0.3


def speak(text: str, voice: str, rate: str, out: Path, tries: int = 2, log=print, backup: bool = False,
          pitch: str = "+0Hz") -> Path | None:
    """Writes an mp3 of the text: Edge voice first, Google voice as backup.
    Returns None (the scene then has music only) if both fail."""
    if not voice:
        return None
    text = for_speech(text)
    errors = []
    for _ in range(tries):
        try:
            asyncio.run(asyncio.wait_for(_speak(text, voice, rate, out, pitch), timeout=60))
            if _ok(out):
                trim_end_silence(out)
                return out
        except Exception as e:  # network hiccups, service changes
            errors.append(f"edge: {e}")
    lang = voice.split("-")[0] or "fil"
    if not backup:  # Google's voice is female only, so it is opt-in
        log(f"Voice failed ({'; '.join(errors[-2:])}); this scene will have no voice")
        return None
    try:
        google_tts(text, lang, out)
        if _ok(out):
            trim_end_silence(out)
            return out
    except Exception as e:
        errors.append(f"google: {e}")
    log(f"Voice failed ({'; '.join(errors[-2:]) or 'empty audio'}); this scene will have no voice")
    return None
