"""Builds a 9:16 animated cartoon story reel: scenes with characters, labels, captions, subtitles,
a free voiceover and optional background music."""
from __future__ import annotations

import math
import random
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from . import cartoon
from .voice import audio_seconds, speak

FPS = 24
W, H = cartoon.W, cartoon.H
FEET_Y = 1330
MIN_SCENE, PAD_AFTER_VOICE = 2.5, 0.6


class VideoError(Exception):
    pass


def pick_music(music_dir: Path) -> Path | None:
    tracks = sorted(p for p in music_dir.glob("*") if p.suffix.lower() in {".mp3", ".m4a", ".aac", ".wav", ".ogg"})
    return random.choice(tracks) if tracks else None


def words_seconds(text: str) -> float:
    return max(MIN_SCENE, len(text.split()) / 2.6 + PAD_AFTER_VOICE)


class Scene:
    """Static layers of one scene, drawn once; frames only move small parts."""

    def __init__(self, scene: dict, cast: dict, duration: float, voice_seconds: float):
        self.duration, self.voice_seconds = duration, voice_seconds
        base = cartoon.background(scene["background"]).copy().convert("RGBA")
        if scene.get("label"):
            pill = cartoon.label_pill(scene["label"], scene.get("label_number") or None)
            base.alpha_composite(pill, ((W - pill.width) // 2, 150))
        sub = cartoon.subtitle_box(scene["narration"])
        base.alpha_composite(sub, ((W - sub.width) // 2, 1640))
        self.base = base.convert("RGB")
        self.caption = cartoon.big_caption(scene["caption"]) if scene.get("caption") else None
        chars = [c for c in scene["characters"] if c["id"] in cast]
        n = len(chars)
        xs = [W // 2] if n == 1 else [int(W * 0.3), int(W * 0.7)]
        scale = 1.0 if n == 1 else 0.8
        self.actors = []
        for i, c in enumerate(chars):
            spec = cast[c["id"]]
            sprites = {
                (blink, talk): cartoon.character_sprite(spec, c["expression"], c["pose"], blink, talk, scale)
                for blink in (False, True) for talk in (False, True)
            }
            self.actors.append({"x": xs[i], "sprites": sprites, "phase": i * 1.7, "talks": i == 0})

    def frame(self, t: float) -> Image.Image:
        img = self.base.copy()
        f = int(t * FPS)
        for a in self.actors:
            blink = (f + int(a["phase"] * 10)) % 70 < 3
            talk = a["talks"] and t < self.voice_seconds and (f // 4) % 2 == 0
            spr = a["sprites"][(blink, talk)]
            bob = int(8 * math.sin(2 * math.pi * 1.2 * t + a["phase"]))
            img.paste(spr, (a["x"] - spr.width // 2, FEET_Y - spr.height + bob), spr)
        if self.caption:
            # pop-in: grow past full size, settle back
            s = 0.5 + 0.62 * (t / 0.25) if t < 0.25 else 1.12 - 0.12 * min(1, (t - 0.25) / 0.15)
            cap = self.caption
            if abs(s - 1) > 0.01:
                cap = cap.resize((max(1, int(cap.width * s)), max(1, int(cap.height * s))), Image.BILINEAR)
            img.paste(cap, ((W - cap.width) // 2, 1440 - cap.height // 2), cap)
        if t < 0.2:  # quick fade in from black
            img = Image.blend(Image.new("RGB", img.size), img, t / 0.2)
        return img


def build_audio(scene_audio: list[tuple[Path | None, float]], music: Path | None, music_volume: float,
                workdir: Path) -> Path:
    """One track: each scene's voice padded to the scene length, plus quiet looping music."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    parts, labels = [], []
    for i, (voice, dur) in enumerate(scene_audio):
        if voice:
            cmd += ["-i", str(voice)]
        else:
            cmd += ["-f", "lavfi", "-t", str(dur), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        parts.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo,apad,atrim=0:{dur:.3f}[a{i}]")
        labels.append(f"[a{i}]")
    total = sum(d for _, d in scene_audio)
    parts.append(f"{''.join(labels)}concat=n={len(labels)}:v=0:a=1[voice]")
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        m = len(scene_audio)
        parts.append(f"[{m}:a]aresample=44100,aformat=channel_layouts=stereo,volume={music_volume},"
                     f"atrim=0:{total:.3f},afade=t=out:st={max(total - 2, 0):.3f}:d=2[music]")
        parts.append("[voice][music]amix=inputs=2:duration=first:normalize=0[out]")
    else:
        parts.append("[voice]anull[out]")
    out = workdir / "audio.m4a"
    cmd += ["-filter_complex", ";".join(parts), "-map", "[out]", "-c:a", "aac", "-b:a", "160k", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        raise VideoError(f"ffmpeg audio failed: {res.stderr[-800:]}")
    return out


def make_reel(post: dict, workdir: Path, voice: str = "", voice_rate: str = "+0%",
              music_dir: Path | None = None, music_volume: float = 0.12, log=print, tts=speak) -> Path:
    if not shutil.which("ffmpeg"):
        raise VideoError("ffmpeg is not installed")
    cast = {c["id"]: c for c in post["cast"]}
    scene_audio: list[tuple[Path | None, float]] = []
    voiced = 0
    for i, sc in enumerate(post["scenes"]):
        mp3 = tts(sc["narration"], voice, voice_rate, workdir / f"voice{i}.mp3", log=log) if voice else None
        if mp3:
            voiced += 1
            scene_audio.append((mp3, max(MIN_SCENE, audio_seconds(mp3) + PAD_AFTER_VOICE)))
        else:
            scene_audio.append((None, words_seconds(sc["narration"])))
    log(f"Voice: {voiced}/{len(post['scenes'])} scenes")
    music = pick_music(music_dir) if music_dir and music_dir.exists() else None
    if music:
        log(f"Music: {music.name}")
    audio = build_audio(scene_audio, music, music_volume, workdir)

    out = workdir / "reel.mp4"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(audio), "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
           "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for sc, (voice_file, dur) in zip(post["scenes"], scene_audio):
            vsec = (dur - PAD_AFTER_VOICE) if voice_file else 0.0
            scene = Scene(sc, cast, dur, vsec)
            for f in range(round(dur * FPS)):
                proc.stdin.write(scene.frame(f / FPS).tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        proc.wait(timeout=600)
    except (BrokenPipeError, OSError) as e:
        proc.kill()
        raise VideoError(f"ffmpeg stopped while writing frames: {proc.stderr.read().decode(errors='replace')[-800:]}") from e
    if proc.returncode != 0 or not out.exists():
        raise VideoError(f"ffmpeg failed: {err[-800:]}")
    return out
