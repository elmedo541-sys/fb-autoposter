import json
import subprocess

from PIL import Image

from autoposter import cartoon, music, writer
from tests.test_autoposter import POST, FakeResp, cfg


def _ok(post):
    return FakeResp(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(post)}]}}]})


def test_short_story_is_used_when_nothing_better(monkeypatch):
    short = dict(POST, beats=POST["beats"][:8])  # 8 usable beats, config wants 14+
    monkeypatch.setattr(writer.requests, "post", lambda *a, **k: _ok(short))
    logs = []
    p = writer.write_post(cfg(reel_beats=26), "reel", "K", "m", [], "x", retries=0, sleep=lambda s: None,
                          log=logs.append)
    assert p["beats"] and p["beats"][-1]["shot"] == "ending"
    assert any("shorter story" in m for m in logs)


def test_busy_gemini_waits_longer_then_second_round(monkeypatch):
    answers = [FakeResp(503, {"error": "high demand"})] * 6 + [_ok(POST)]
    monkeypatch.setattr(writer.requests, "post", lambda *a, **k: answers.pop(0))
    waits = []
    p = writer.write_post(cfg(), "reel", "K", "gemini-3.5-flash-lite", [], "x", retries=1, sleep=waits.append,
                          log=lambda *_: None)
    assert p["beats"]
    assert 20 in waits and 120 in waits


def test_mood_is_kept_and_inferred():
    raw = json.loads(json.dumps(POST))
    raw["beats"][0]["mood"] = "SAD"
    raw["beats"][1]["mood"] = "disco"
    p = writer.clean_post(raw, cfg(), "reel")
    assert p["beats"][0]["mood"] == "sad" and p["beats"][1]["mood"] == ""
    for b in p["beats"]:
        assert music.beat_mood(b) in music.MOODS
    assert "mood" in writer.reel_format()


def test_music_sections_merge_and_track(tmp_path):
    beats = [{"mood": "sad"}, {"mood": "sad"}, {"mood": "tense"}, {"mood": "happy"}, {"mood": "funny"}]
    parts = music.sections(beats, [3, 3, 6, 1.5, 6])
    assert parts[0] == ("sad", 6) and sum(d for _, d in parts) == 19.5
    assert all(d >= music.MIN_SECTION for _, d in parts)
    out = music.build_track(parts, tmp_path, None, seed=1, log=lambda *_: None)
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-of", "json", str(out)],
                                     capture_output=True, text=True).stdout)
    assert abs(float(info["format"]["duration"]) - 19.5) < 1.6


def test_new_outfits_hats_extras_and_effects():
    for i, hat in enumerate(cartoon.HATS):
        spec = {"gender": "female" if i % 2 else "male", "hat": hat, "outfit": cartoon.OUTFITS[i % len(cartoon.OUTFITS)],
                "extras": [cartoon.EXTRAS[i % len(cartoon.EXTRAS)], cartoon.EXTRAS[(i + 2) % len(cartoon.EXTRAS)]]}
        spr = cartoon.character_sprite(spec, cartoon.EXPRESSIONS[i % 8], "wave2", "none", scale=0.8)
        assert spr.getbbox() and "head" in spr.info
    img = Image.new("RGB", (400, 400), "white")
    for e in cartoon.EXPRESSIONS:
        cartoon.emotion_fx(img, e, "think", (200, 200, 80), 0.3)
    assert img.getbbox()


def test_cast_outfit_is_cleaned():
    raw = json.loads(json.dumps(POST))
    raw["cast"][0].update(outfit="tie", extras=["glasses", "cape", "mustache", "beard"])
    raw["cast"][1].update(outfit="spacesuit")
    p = writer.clean_post(raw, cfg(), "reel")
    assert p["cast"][0]["outfit"] == "tie" and p["cast"][0]["extras"] == ["glasses", "mustache"]
    assert p["cast"][1]["outfit"] == "shirt"


def test_narrator_reads_pesos_the_filipino_way():
    from autoposter.voice import for_speech
    assert for_speech("May ₱1,200 siya 💸, 20% ipon, ₱5k lang!") == "May 1,200 piso siya, 20 porsyento ipon, 5000 piso lang!"


def test_voice_pitch_is_checked(tmp_path):
    import pytest
    from autoposter.config import ConfigError, load_page_config
    f = tmp_path / "page.yaml"
    f.write_text('page_name: X\ntopic: y\nvoice_pitch: "-6Hz"\n', encoding="utf-8")
    assert load_page_config(f).voice_pitch == "-6Hz"
    f.write_text('page_name: X\ntopic: y\nvoice_pitch: "deep"\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        load_page_config(f)


def test_both_character_styles_draw():
    for style in ("stick", "round"):
        for i, hat in enumerate(cartoon.HATS):
            spec = {"style": style, "hat": hat, "gender": "female" if i % 2 else "male",
                    "hair": cartoon.HAIR_STYLES[i % len(cartoon.HAIR_STYLES)], "outfit": cartoon.OUTFITS[i % 7]}
            for pose in cartoon.POSES:
                spr = cartoon.character_sprite(spec, cartoon.EXPRESSIONS[i % 8], pose, cartoon.PROPS[i % 5], scale=0.5)
                assert spr.getbbox() and "head" in spr.info
    assert cartoon.background("barangay").size == (1080, 1920)
