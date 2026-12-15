"""Builds a 9:16 reel with ffmpeg: moving background + text slides + optional music."""
from __future__ import annotations

import random
import shutil
import subprocess
from pathlib import Path

from .render import REEL_SIZE, drawn_background, photo_background, render_reel_slide

W, H = REEL_SIZE
FADE = 0.4


class VideoError(Exception):
    pass


def pick_music(music_dir: Path) -> Path | None:
    tracks = sorted(p for p in music_dir.glob("*") if p.suffix.lower() in {".mp3", ".m4a", ".aac", ".wav", ".ogg"})
    return random.choice(tracks) if tracks else None


def build_command(slides: list[Path], seconds: float, bg: Path, bg_is_video: bool,
                  music: Path | None, out: Path) -> list[str]:
    total = round(len(slides) * seconds, 2)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if bg_is_video:
        cmd += ["-stream_loop", "-1", "-i", str(bg)]
        base = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                f"fps=30,eq=brightness=-0.08:saturation=0.9,setsar=1[bg0]")
    else:
        # slow pan across a slightly larger still image (cheap Ken Burns effect)
        cmd += ["-loop", "1", "-framerate", "30", "-i", str(bg)]
        base = (f"[0:v]scale={int(W * 1.12)}:{int(H * 1.12)},"
                f"crop={W}:{H}:x='(in_w-{W})*t/{total}':y='(in_h-{H})/2',setsar=1,format=yuv420p[bg0]")
    for s in slides:
        cmd += ["-loop", "1", "-framerate", "30", "-t", str(total), "-i", str(s)]
    audio_idx = len(slides) + 1
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        audio = (f"[{audio_idx}:a]volume=0.35,afade=t=in:d=1,"
                 f"afade=t=out:st={max(total - 1.5, 0)}:d=1.5[aout]")
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        audio = f"[{audio_idx}:a]anull[aout]"
    parts = [base]
    last = "bg0"
    for i in range(len(slides)):
        a, b = round(i * seconds, 2), round((i + 1) * seconds, 2)
        parts.append(f"[{i + 1}:v]format=rgba,fade=t=in:st={a}:d={FADE}:alpha=1,"
                     f"fade=t=out:st={b - FADE}:d={FADE}:alpha=1[s{i}]")
        parts.append(f"[{last}][s{i}]overlay=0:0:enable='between(t,{a},{b})'[v{i}]")
        last = f"v{i}"
    parts.append(audio)
    cmd += ["-filter_complex", ";".join(parts), "-map", f"[{last}]", "-map", "[aout]",
            "-t", str(total), "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
            "-movflags", "+faststart", str(out)]
    return cmd


def make_reel(post: dict, page_name: str, colors: list[str], seconds: float, workdir: Path,
              bg_video: Path | None = None, bg_photo: Path | None = None,
              music_dir: Path | None = None, log=print) -> Path:
    if not shutil.which("ffmpeg"):
        raise VideoError("ffmpeg is not installed")
    slides = [render_reel_slide(t, i, len(post["slides"]), page_name, colors, workdir / f"slide{i}.png")
              for i, t in enumerate(post["slides"])]
    if bg_video:
        bg, is_video = bg_video, True
    else:
        still = photo_background(bg_photo, REEL_SIZE) if bg_photo else drawn_background(REEL_SIZE, colors)
        bg, is_video = workdir / "reel_bg.jpg", False
        still.save(bg, "JPEG", quality=92)
    music = pick_music(music_dir) if music_dir and music_dir.exists() else None
    if music:
        log(f"Music: {music.name}")
    out = workdir / "reel.mp4"
    cmd = build_command(slides, seconds, bg, is_video, music, out)
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if res.returncode != 0 or not out.exists():
        raise VideoError(f"ffmpeg failed: {res.stderr[-800:]}")
    return out
