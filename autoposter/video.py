"""Builds the 9:16 cartoon story reel: one shot per story beat, running captions synced to a free
male voiceover, speech bubbles, RULE boards, phone-call split screens and a share/follow ending."""
from __future__ import annotations

import math
import random
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from . import cartoon as C
from . import music as moodmusic
from . import video3d
from .voice import audio_seconds, speak, word_times

FPS = 24
W, H = C.W, C.H
MIN_BEAT, PAD = 1.2, 0.25


class VideoError(Exception):
    pass


def words_seconds(text: str) -> float:
    return max(MIN_BEAT, len(text.split()) / 2.6 + PAD)


# ------------------------------------------------------------------ captions
def chunk_words(text: str, max_words: int = 3, max_chars: int = 18) -> list[list[str]]:
    chunks, cur = [], []
    for w in text.split():
        if cur and (len(cur) >= max_words or len(" ".join(cur + [w])) > max_chars):
            chunks.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.!?,;:]$", w):  # break after punctuation, like a person reading
            chunks.append(cur)
            cur = []
    return chunks + ([cur] if cur else [])


def chunk_times(chunks: list[list[str]], speech: float, times: list[tuple[float, str]]) -> list[float]:
    """Start time of each chunk: from the voice's word timings when they line up, else by letter count."""
    words = [w for c in chunks for w in c]
    norm = [re.sub(r"\W", "", w.lower()) for w in words]
    starts: list[float] = []
    if times:
        # walk both lists; voice words are often the same words without punctuation
        j, wt = 0, [None] * len(words)
        for i, n in enumerate(norm):
            for k in range(j, min(j + 3, len(times))):
                if re.sub(r"\W", "", times[k][1].lower()) == n:
                    wt[i], j = times[k][0], k + 1
                    break
        if sum(x is not None for x in wt) >= len(words) * 0.6:
            idx = 0
            last = 0.0
            for c in chunks:
                t = next((x for x in wt[idx: idx + len(c)] if x is not None), None)
                last = max(last, t if t is not None else last)
                starts.append(last)
                idx += len(c)
            return starts
    total = sum(len(w) + 1 for w in words) or 1
    acc = 0
    for c in chunks:
        starts.append(speech * acc / total)
        acc += sum(len(w) + 1 for w in c)
    return starts


# ------------------------------------------------------------------ one beat
class Beat:
    def __init__(self, beat: dict, cast: dict, duration: float, speech: float, times: list[tuple[float, str]]):
        self.b, self.dur, self.speech = beat, duration, speech
        shot = beat["shot"]
        if shot == "compare":
            base = C.compare_background(beat.get("top_label") or "MALI", beat.get("bottom_label") or "TAMA").copy()
        elif shot == "call":
            base = C.call_background(beat.get("top_place") or "SAUDI", beat.get("bottom_place") or "PINAS").copy()
        elif shot == "rule":
            base = C.background("wood").copy()
        elif shot == "ending":
            base = C.background("red_house").copy()
        else:
            base = C.background(beat["background"]).copy()
        base = base.convert("RGBA")

        if beat.get("pill"):
            p = C.pill(beat["pill"], beat.get("pill_icon") or "!",
                       (34, 90, 54) if (beat.get("pill_icon") == "₱") else (122, 34, 40))
            base.alpha_composite(p, ((W - p.width) // 2, 110))
        if shot == "ending":
            sp = C.share_pills()
            base.alpha_composite(sp, ((W - sp.width) // 2, 300))
        if beat.get("sign"):
            style = beat.get("sign_style") or "red"
            s = C.sign(beat["sign"], style)
            y = {"stamp": 260, "banner": 560}.get(style, 420) if shot != "ending" else 420
            base.alpha_composite(s, ((W - s.width) // 2, y))

        self.dynamic = []  # (kind, data)
        if shot == "rule":
            badge = C.rule_badge(beat.get("rule_number") or 1, beat.get("rule_title") or "",
                                 beat.get("rule_label") or "RULE")
            base.alpha_composite(badge, ((W - badge.width) // 2, 180))
            vis = beat.get("rule_visual") or "none"
            top = 190 + badge.height + 40
            if vis == "jar":
                if beat.get("big_text"):
                    t = C.big_number(beat["big_text"]).resize((int(W * 0.6), int(C.big_number(beat["big_text"]).height * 0.6)))
                    base.alpha_composite(t, ((W - t.width) // 2, top))
                    top += t.height
                self.dynamic.append(("jar", (top + 20, beat.get("jar_fill", 0.6), beat.get("jar_label") or "IPON")))
            elif vis == "list":
                self.dynamic.append(("list", (top + 10, beat.get("list_title") or "", beat.get("list_items") or [])))
            elif vis == "stop":
                st = C.stop_sign(beat.get("big_text") or "HINDI")
                self.dynamic.append(("pop", (st, (W - st.width) // 2, top + 60)))
            elif vis == "number" and beat.get("big_text"):
                n = C.big_number(beat["big_text"])
                self.dynamic.append(("pop", (n, 0, 820)))

        # characters
        chars = [c for c in beat.get("characters", []) if c["id"] in cast]
        self.actors = []
        if shot == "call":
            slots = [(310, 800, 0.72), (740, 1390, 0.72)]
        elif shot == "compare":
            slots = [(600, 835, 0.8), (600, 1470, 0.8)]
        elif shot == "rule":
            slots = [(300, FEET_RULE, 0.6), (780, FEET_RULE, 0.6)] if beat.get("rule_visual") == "stop" else []
        else:
            n = len(chars)
            sc = 1.65 if beat.get("closeup") and n == 1 else {1: 1.0, 2: 0.95, 3: 0.85}.get(n, 0.74)
            xs = [W // 2] if n == 1 else [int(W * (i + 0.5) / n) for i in range(n)]
            if n == 2:
                xs = [300, 780]
            feet = C.FEET_Y + (150 if beat.get("closeup") else 0)
            slots = [(x, feet, sc) for x in xs]
        for (x, feet, sc), c in zip(slots, chars):
            spec = cast[c["id"]]
            talks = c["id"] == beat.get("speaker")
            prop = c.get("prop") or "none"
            action = c.get("action") or "none"
            if prop == "phone" and action in ("give", "work", "count", "sit"):
                action = "none"
            cycle = C.action_cycle(action, c["pose"], prop)
            sprites = {(bl, tk, ps): C.character_sprite(spec, c["expression"], ps, prop, bl, tk, sc)
                       for bl in (False, True) for tk in ((False, True) if talks else (False,))
                       for ps in set(cycle["poses"]) | set(cycle.get("rest", []))}
            if prop == "suitcase":
                s = C.suitcase(sc)
                base.alpha_composite(s, (min(W - s.width, x + int(150 * sc)), feet - s.height))
            if action == "sit":
                bench = C.bench(sc)
                base.alpha_composite(bench, (x - bench.width // 2, feet - int(150 * sc) - bench.height // 2))
            self.actors.append({"x": x, "feet": feet, "sprites": sprites, "talks": talks, "cycle": cycle,
                                "action": action, "expression": c["expression"],
                                "pose": "phone" if prop == "phone" else c["pose"],
                                "phase": random.random() * 6, "id": c["id"], "scale": sc})

        self.bubble = None
        if beat.get("bubble"):
            who = next((a for a in self.actors if a["id"] == beat.get("speaker")), self.actors[0] if self.actors else None)
            if who:
                spr = who["sprites"][(False, False, who["cycle"]["poses"][0])]
                right = who["x"] > W // 2
                bub = C.bubble(beat["bubble"], tail_right=right)
                bx = who["x"] - bub.width + 110 if right else who["x"] - 110
                bx = max(20, min(W - bub.width - 20, bx))
                by = max(20, who["feet"] - spr.height - bub.height - 10)
                self.bubble = (bub, bx, by)
            else:
                bub = C.bubble(beat["bubble"])
                self.bubble = (bub, (W - bub.width) // 2, 600)

        self.base = base.convert("RGB")
        hl = {re.sub(r"[^\w₱%]", "", w.lower()) for phrase in beat.get("highlight", []) for w in phrase.split()}
        chunks = chunk_words(beat["narration"])
        self.caps = list(zip(chunk_times(chunks, speech, times), [C.caption(c, hl) for c in chunks]))
        self._jar_cache: dict[int, Image.Image] = {}
        self._list_cache: dict[int, Image.Image] = {}

    @staticmethod
    def _pop(t: float, d: float = 0.18) -> float:
        if t >= d + 0.1:
            return 1.0
        if t < d:
            return 0.6 + 0.5 * t / d
        return 1.1 - (t - d) / 0.1 * 0.1

    def _paste_scaled(self, img, layer, x, y, s):
        if abs(s - 1) > 0.01:
            nw, nh = max(1, int(layer.width * s)), max(1, int(layer.height * s))
            x, y = x + (layer.width - nw) // 2, y + (layer.height - nh) // 2
            layer = layer.resize((nw, nh), Image.BILINEAR)
        img.paste(layer, (x, y), layer)

    def _motion(self, a: dict, t: float, f: int) -> tuple[str, int]:
        """Which pose to show and where the actor is now (walking in/out moves them across the screen)."""
        cyc = a["cycle"]
        poses, every = cyc["poses"], cyc["every"]
        moving = poses[(f // every) % len(poses)]
        rest = (cyc.get("rest") or [poses[0]])[0]
        x = a["x"]
        start = -260 if x < W // 2 else W + 260
        if a["action"] in ("walk_in", "run_in"):
            dur = 0.8 if a["action"] == "run_in" else 1.5
            if t >= dur:
                return rest, x
            k = t / dur
            return moving, int(start + (x - start) * (1 - (1 - k) ** 2))
        if a["action"] == "walk_out":
            go = max(0.6, self.dur - 1.6)
            if t < go:
                return rest, x
            k = min(1.0, (t - go) / 1.5)
            end = W + 260 if x >= W // 2 else -260
            return moving, int(x + (end - x) * k * k)
        return moving, x

    def frame(self, t: float) -> Image.Image:
        img = self.base.copy()
        f = int(t * FPS)
        for kind, data in self.dynamic:
            if kind == "jar":
                top, fill, label = data
                level = round(fill * min(1.0, t / max(0.5, self.dur * 0.6)) * 30)
                if level not in self._jar_cache:
                    self._jar_cache[level] = C.jar(level / 30, label)
                j = self._jar_cache[level]
                img.paste(j, ((W - j.width) // 2, top), j)
            elif kind == "list":
                top, title, items = data
                n = len(items)
                shown = min(n, 1 + int(n * t / max(0.5, self.dur * 0.85))) if n else 0
                if shown not in self._list_cache:
                    self._list_cache[shown] = C.budget_list(title, items, shown)
                li = self._list_cache[shown]
                img.paste(li, ((W - li.width) // 2, top), li)
            elif kind == "pop":
                layer, x, y = data
                self._paste_scaled(img, layer, x, y, self._pop(t))
        for a in self.actors:
            blink = (f + int(a["phase"] * 10)) % 80 < 3
            talk = a["talks"] and (f // 4) % 2 == 0 and t < max(self.speech, 0.8)
            pose, ax = self._motion(a, t, f)
            spr = a["sprites"][(blink, talk, pose)]
            bob = int(5 * math.sin(2 * math.pi * 1.1 * t + a["phase"]))
            dx = 0
            if a["pose"] == "celebrate" or a["action"] == "jump":  # little jumps
                bob = -int(38 * a["scale"] * abs(math.sin(math.pi * 2.2 * t + a["phase"])))
            elif a["action"] in ("walk_in", "walk_out", "run_in") and pose not in a["cycle"].get("rest", []):
                bob = -int(10 * a["scale"] * abs(math.sin(math.pi * f / a["cycle"]["every"])))
            elif a["expression"] in ("angry", "worried") and (f // 3) % 8 < 2:  # quick shake
                dx = int((9 if (f % 2) else -9) * a["scale"])
            x0, y0 = ax - spr.width // 2 + dx, a["feet"] - spr.height + bob
            img.paste(spr, (x0, y0), spr)
            hx, hy, hr = spr.info.get("head", (spr.width / 2, spr.height * 0.25, spr.width * 0.3))
            C.emotion_fx(img, a["expression"], a["pose"], (x0 + hx, y0 + hy, hr), t + a["phase"])
        if self.bubble:
            bub, bx, by = self.bubble
            self._paste_scaled(img, bub, bx, by, self._pop(t))
        cap = None
        start = 0.0
        for st, c in self.caps:
            if t + 1e-6 >= st:
                cap, start = c, st
        if cap is not None:
            self._paste_scaled(img, cap, 0, C.CAPTION_Y - cap.height // 2, self._pop(t - start, 0.08) if t - start < 0.2 else 1)
        return img


FEET_RULE = 1390


# ------------------------------------------------------------------ audio + encode
def build_audio(beat_audio: list[tuple[Path | None, float]], music: Path | None, music_volume: float,
                workdir: Path) -> Path:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    parts, labels = [], []
    for i, (voice, dur) in enumerate(beat_audio):
        if voice:
            cmd += ["-i", str(voice)]
        else:
            cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        parts.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo,apad,atrim=0:{dur:.3f}[a{i}]")
        labels.append(f"[a{i}]")
    total = sum(d for _, d in beat_audio)
    parts.append(f"{''.join(labels)}concat=n={len(labels)}:v=0:a=1[voice]")
    if music and music_volume > 0:
        m = len(beat_audio)
        cmd += ["-i", str(music)]
        parts.append(f"[{m}:a]aresample=44100,aformat=channel_layouts=stereo,volume={music_volume},apad,"
                     f"atrim=0:{total:.3f},afade=t=in:d=1,afade=t=out:st={max(total - 2, 0):.3f}:d=2[music]")
        # duck the music while the narrator speaks, let it come up between sentences
        parts.append("[voice]asplit=2[v1][v2]")
        parts.append("[music][v2]sidechaincompress=threshold=0.02:ratio=4:attack=30:release=450[duck]")
        parts.append("[v1][duck]amix=inputs=2:duration=first:normalize=0[out]")
    else:
        parts.append("[voice]anull[out]")
    out = workdir / "audio.m4a"
    # many inputs: write the filter to a file so the command line stays short on every OS
    script = workdir / "audio_filter.txt"
    script.write_text(";".join(parts), encoding="utf-8")
    cmd += ["-filter_complex_script", str(script), "-map", "[out]", "-c:a", "aac", "-b:a", "160k", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if res.returncode != 0:
        raise VideoError(f"ffmpeg audio failed: {res.stderr[-800:]}")
    return out


def make_reel(post: dict, workdir: Path, voice: str = "", voice_rate: str = "+0%",
              music_dir: Path | None = None, music_volume: float = 0.0, log=print, tts=speak,
              char_style: str = "stick", render_style: str = "3d") -> Path:
    if not shutil.which("ffmpeg"):
        raise VideoError("ffmpeg is not installed")
    cast = {c["id"]: dict(c, style=char_style) for c in post["cast"]}
    beat_audio, timing, voiced = [], [], 0
    for i, b in enumerate(post["beats"]):
        mp3 = tts(b["narration"], voice, voice_rate, workdir / f"voice{i:02d}.mp3", log=log) if voice else None
        if mp3:
            voiced += 1
            speech = audio_seconds(mp3)
            beat_audio.append((mp3, max(MIN_BEAT, speech + PAD)))
            timing.append((speech, word_times(mp3)))
        else:
            d = words_seconds(b["narration"])
            beat_audio.append((None, d))
            timing.append((d - PAD, []))
    log(f"Voice: {voiced}/{len(post['beats'])} beats")
    music = None
    if music_volume > 0:
        mood_parts = moodmusic.sections(post["beats"], [d for _, d in beat_audio])
        music = moodmusic.build_track(mood_parts, workdir, music_dir, log=log)
    audio = build_audio(beat_audio, music, music_volume, workdir)

    out = workdir / "reel.mp4"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(audio), "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
           "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out)]
    use3d = render_style == "3d" and video3d.available()
    if render_style == "3d" and not use3d:
        log("3D pictures are missing; using the 2D cartoon style")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    frames, err = 0, ""
    try:
        for i, (b, (_, dur), (speech, times)) in enumerate(zip(post["beats"], beat_audio, timing)):
            if use3d and b["shot"] != "rule":
                beat = video3d.Beat3D(b, cast, dur, speech, times, i)
            else:
                beat = Beat(b, cast, dur, speech, times)
            n = round((frames / FPS + dur) * FPS) - frames  # keeps video in step with the audio
            for k in range(n):
                proc.stdin.write(beat.frame(k / FPS).tobytes())
            frames += n
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        proc.wait(timeout=900)
    except (BrokenPipeError, OSError) as e:
        proc.kill()
        raise VideoError(f"ffmpeg stopped while writing frames: {proc.stderr.read().decode(errors='replace')[-800:]}") from e
    if proc.returncode != 0 or not out.exists():
        raise VideoError(f"ffmpeg failed: {err[-800:]}")
    return out
