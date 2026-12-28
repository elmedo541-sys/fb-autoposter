"""Free background music that follows the feeling of each part of the story.

Each beat has a mood (happy, sad, tense, hopeful, funny, calm). Beats in a row with the same mood become one
music section, and sections crossfade into each other. The music is synthesised here (no downloads, no
licences to worry about). To use your own songs instead, put mp3 files in music/<mood>/ (e.g. music/sad/).
"""
from __future__ import annotations

import random
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
MOODS = ("happy", "sad", "tense", "hopeful", "funny", "calm")
EXPRESSION_MOOD = {"sad": "sad", "crying": "sad", "worried": "tense", "angry": "tense", "surprised": "tense",
                   "happy": "happy", "proud": "hopeful", "neutral": "calm"}

# semitone offsets from the key root for chords (triads/sevenths) and tempo in beats per minute
STYLES = {
    "happy":   {"root": 60, "bpm": 112, "chords": [[0, 4, 7], [7, 11, 14], [9, 12, 16], [5, 9, 12]], "arp": "up", "bass": True},
    "funny":   {"root": 62, "bpm": 132, "chords": [[0, 4, 7], [5, 9, 12], [7, 11, 14], [0, 4, 7]], "arp": "bounce", "bass": True},
    "hopeful": {"root": 57, "bpm": 92, "chords": [[5, 9, 12, 16], [7, 11, 14], [0, 4, 7, 11], [9, 12, 16]], "arp": "up", "bass": True},
    "sad":     {"root": 57, "bpm": 66, "chords": [[0, 3, 7], [-4, 0, 3], [-9, -5, -2], [-5, -2, 2]], "arp": "slow", "bass": True},
    "tense":   {"root": 50, "bpm": 100, "chords": [[0, 3, 7], [1, 5, 8], [0, 3, 7], [-1, 3, 6]], "arp": "pulse", "bass": True},
    "calm":    {"root": 60, "bpm": 76, "chords": [[0, 4, 7, 11], [5, 9, 12, 16], [9, 12, 16], [7, 11, 14]], "arp": "slow", "bass": False},
}


MIN_SECTION = 2.5


def beat_mood(beat: dict) -> str:
    mood = str(beat.get("mood", "")).lower()
    if mood in MOODS:
        return mood
    if beat.get("shot") == "ending":
        return "happy"
    if beat.get("shot") == "rule":
        return "hopeful"
    exprs = [c.get("expression") for c in beat.get("characters", [])]
    for e in exprs:
        if e in ("sad", "crying", "worried", "angry"):
            return EXPRESSION_MOOD[e]
    return EXPRESSION_MOOD.get(exprs[0], "calm") if exprs else "calm"


def sections(beats: list[dict], durations: list[float]) -> list[tuple[str, float]]:
    out: list[list] = []
    for b, d in zip(beats, durations):
        m = beat_mood(b)
        if out and out[-1][0] == m:
            out[-1][1] += d
        else:
            out.append([m, d])
    # very short sections sound jumpy: merge anything under MIN_SECTION into the one before it
    merged: list[list] = []
    for m, d in out:
        if merged and d < MIN_SECTION:
            merged[-1][1] += d
        else:
            merged.append([m, d])
    if len(merged) > 1 and merged[0][1] < MIN_SECTION:
        merged[1][1] += merged[0][1]
        merged.pop(0)
    return [(m, d) for m, d in merged]


def _freq(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _tone(freq: float, dur: float, kind: str, rnd: random.Random) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    if kind == "pad":
        det = 1 + rnd.uniform(-0.002, 0.002)
        w = (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * det * 2 * t)
             + 0.25 * np.sin(2 * np.pi * freq * 3 * t))
        env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6).clip(0)
        return 0.18 * w * env
    if kind == "pluck":  # soft piano / marimba-like
        w = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t) + 0.12 * np.sin(2 * np.pi * freq * 3 * t)
        env = np.exp(-t * 4.5) * np.minimum(1, t / 0.01)
        return 0.32 * w * env
    if kind == "pizz":
        w = np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 2 * t)
        env = np.exp(-t * 14) * np.minimum(1, t / 0.008)
        return 0.38 * w * env
    if kind == "bass":
        w = np.sin(2 * np.pi * freq * t) + 0.2 * np.sin(2 * np.pi * freq * 2 * t)
        env = np.exp(-t * 2.2) * np.minimum(1, t / 0.01)
        return 0.35 * w * env
    raise ValueError(kind)


def _add(buf: np.ndarray, sig: np.ndarray, start: int) -> None:
    end = min(len(buf), start + len(sig))
    if start < end:
        buf[start:end] += sig[: end - start]


def synth(mood: str, seconds: float, seed: int = 0) -> np.ndarray:
    st = STYLES.get(mood, STYLES["calm"])
    rnd = random.Random(seed)
    n = int(seconds * SR) + SR
    buf = np.zeros(n)
    beat = 60.0 / st["bpm"]
    bar = beat * 4
    root = st["root"]
    t, i = 0.0, 0
    while t < seconds + bar:
        chord = st["chords"][i % len(st["chords"])]
        s = int(t * SR)
        for off in chord:  # sustained pad
            _add(buf, _tone(_freq(root + off - 12), bar + 0.6, "pad", rnd), s)
        if st["bass"]:
            _add(buf, _tone(_freq(root + chord[0] - 24), beat * 2, "bass", rnd), s)
            _add(buf, _tone(_freq(root + chord[0] - 24), beat * 2, "bass", rnd), s + int(beat * 2 * SR))
        notes = [root + o for o in chord] + [root + chord[0] + 12]
        arp = st["arp"]
        if arp == "up":
            steps = [(k * beat / 2, notes[k % len(notes)]) for k in range(8)]
        elif arp == "bounce":
            seq = [0, 2, 1, 3, 2, 1, 3, 4]
            steps = [(k * beat / 2, notes[seq[k] % len(notes)] + (12 if k % 4 == 3 else 0)) for k in range(8)]
        elif arp == "slow":
            steps = [(k * beat, notes[[0, 2, 1, 3][k] % len(notes)]) for k in range(4)]
        else:  # pulse: repeated low notes, uneasy
            steps = [(k * beat / 2, root + chord[0] - (12 if k % 2 else 0)) for k in range(8)]
        kind = "pizz" if arp in ("bounce", "pulse") else "pluck"
        for dt, note in steps:
            _add(buf, _tone(_freq(note), beat * 1.5, kind, rnd), s + int(dt * SR))
        t += bar
        i += 1
    return buf[: int(seconds * SR)]


def _load_user_track(path: Path, seconds: float, workdir: Path) -> np.ndarray | None:
    raw = workdir / f"_m_{path.stem}.raw"
    res = subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", str(path), "-t", f"{seconds:.3f}",
                          "-ac", "1", "-ar", str(SR), "-f", "f32le", str(raw)], capture_output=True, timeout=300)
    if res.returncode != 0 or not raw.exists():
        return None
    data = np.fromfile(raw, dtype=np.float32).astype(np.float64)
    raw.unlink(missing_ok=True)
    return data * 0.5


def build_track(parts: list[tuple[str, float]], workdir: Path, music_dir: Path | None = None,
                seed: int | None = None, log=print) -> Path:
    """Writes music.wav: one section per mood, 1.2 s crossfades, gentle fade in/out."""
    rnd = random.Random(seed)
    fade = int(1.2 * SR)
    total = int(sum(d for _, d in parts) * SR)
    out = np.zeros(total + fade)
    pos = 0
    for idx, (mood, dur) in enumerate(parts):
        length = int(dur * SR)
        seg = None
        folder = (music_dir / mood) if music_dir else None
        if folder and folder.is_dir():
            tracks = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg"))
            if tracks:
                seg = _load_user_track(rnd.choice(tracks), dur + 1.2, workdir)
        if seg is None:
            seg = synth(mood, dur + 1.2, rnd.randint(0, 10**6))
        seg = seg[: length + fade]
        env = np.ones(len(seg))
        k = min(fade, len(seg))
        if idx > 0:
            env[:k] *= np.linspace(0, 1, k)
        env[-k:] *= np.linspace(1, 0, k)
        _add(out, seg * env, pos)
        pos += length
    out = out[:total]
    peak = np.max(np.abs(out)) or 1.0
    out = out / peak * 0.8
    path = workdir / "music.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((out * 32767).astype("<i2").tobytes())
    log("Music: " + ", ".join(f"{m} {d:.0f}s" for m, d in parts))
    return path
