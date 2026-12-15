import datetime as dt
import json
import subprocess
from pathlib import Path

import pytest

from autoposter import facebook, main, stock, writer
from autoposter.config import ConfigError, PageConfig, load_page_config, load_secrets
from autoposter.render import drawable

POST = {
    "title": "₱20 a day challenge", "caption": "Kaya mo 'to! 💪", "hashtags": ["ipon", "#Ipon", "#pera tips"],
    "headline": "Ang ₱20 kada araw ay ₱7,300 sa isang taon", "subtext": "Disiplina lang.",
    "slides": ["Akala mo maliit lang? 🤔", "₱600 kada buwan", "I-follow!"], "background_query": "coins jar",
}


def cfg(**kw):
    base = dict(page_name="Test Page", topic="money tips", reel_slides=3, seconds_per_slide=2)
    base.update(kw)
    return PageConfig(**base)


# ---------- config ----------
def test_repo_page_yaml_is_valid():
    c = load_page_config()
    assert c.page_name and c.formats


def test_legends_example_is_valid():
    assert load_page_config(Path(__file__).parent.parent / "page.legends.example.yaml").story_list


def test_config_rejects_unknown_and_bad_format(tmp_path):
    p = tmp_path / "page.yaml"
    p.write_text("page_name: a\ntopic: b\ncolour: red\n")
    with pytest.raises(ConfigError, match="unknown"):
        load_page_config(p)
    p.write_text("page_name: a\ntopic: b\nformats: [video]\n")
    with pytest.raises(ConfigError, match="formats"):
        load_page_config(p)


def test_secrets_required(monkeypatch):
    for k in ("GEMINI_API_KEY", "FB_PAGE_ID", "FB_PAGE_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(ConfigError, match="GEMINI_API_KEY, FB_PAGE_ID, FB_PAGE_TOKEN"):
        load_secrets()
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert load_secrets(require_facebook=False).gemini_model == "gemini-2.5-flash"


# ---------- writer ----------
def test_clean_post_normalises_hashtags_and_slides():
    p = writer.clean_post(POST, cfg(max_hashtags=5))
    assert p["hashtags"] == ["#ipon", "#peratips"]
    assert len(p["slides"]) == 3
    assert writer.full_caption(p).endswith("#ipon #peratips")


def test_prompt_contains_rules_story_and_history():
    c = cfg(story_list=["Maria Makiling", "Bakunawa"], language="Bisaya")
    prompt = writer.build_prompt(c, "reel", ["Maria Makiling legend"], "2026-12-15")
    assert "Bisaya" in prompt and "Bakunawa" in prompt and "Do NOT repeat" in prompt
    assert "Today's subject: Maria Makiling" not in prompt


class FakeResp:
    def __init__(self, status, payload):
        self.status_code, self._p = status, payload
        self.text = json.dumps(payload)

    def json(self):
        return self._p


def test_write_post_falls_back_to_next_model(monkeypatch):
    calls = []

    def fake_post(url, json, timeout, headers):
        calls.append(url)
        assert headers["x-goog-api-key"] == "KEY"
        if "flash-lite" not in url:
            return FakeResp(429, {"error": "quota"})
        return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(POST)}]}}]})

    monkeypatch.setattr(writer.requests, "post", fake_post)
    p = writer.write_post(cfg(), "reel", "KEY", "gemini-2.5-flash", [], "2026-12-15", retries=1, sleep=lambda s: None)
    assert p["title"] == POST["title"]
    assert sum("flash-lite" not in u for u in calls) == 2  # 429 is retried once, then fallback


def test_write_post_bad_key_fails_fast(monkeypatch):
    monkeypatch.setattr(writer.requests, "post", lambda *a, **k: FakeResp(400, {"error": "API key not valid"}))
    with pytest.raises(writer.WriterError, match="GEMINI_API_KEY is not valid"):
        writer.write_post(cfg(), "text", "BAD", "gemini-2.5-flash", [], "x", sleep=lambda s: None)


# ---------- rendering ----------
def test_drawable_strips_emoji_keeps_peso():
    assert drawable("Ipon ₱20 🤔💪 ngayon!") == "Ipon ₱20 ngayon!"


def test_feed_image(tmp_path):
    from PIL import Image
    from autoposter.render import render_feed_image
    out = render_feed_image(POST, "Test Page", ["#111111", "#222222", "#FFC93C"], tmp_path / "a.jpg")
    assert Image.open(out).size == (1080, 1350)


def test_reel_video(tmp_path):
    from autoposter.video import make_reel
    out = make_reel(POST, "Test Page", ["#111111", "#222222", "#FFC93C"], 2, tmp_path, log=lambda *_: None)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height",
                            "-show_entries", "format=duration", "-of", "json", str(out)],
                           capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    v = [s for s in info["streams"] if s["codec_name"] == "h264"][0]
    assert (v["width"], v["height"]) == (1080, 1920)
    assert any(s["codec_name"] == "aac" for s in info["streams"])
    assert abs(float(info["format"]["duration"]) - 6) < 0.2


# ---------- stock ----------
def test_pick_video_file_prefers_small_portrait():
    v = {"video_files": [
        {"file_type": "video/mp4", "width": 1920, "height": 1080, "link": "landscape"},
        {"file_type": "video/mp4", "width": 2160, "height": 3840, "link": "4k"},
        {"file_type": "video/mp4", "width": 1080, "height": 1920, "link": "hd"},
        {"file_type": "video/mp4", "width": 540, "height": 960, "link": "tiny"}]}
    assert stock.pick_video_file(v) == "hd"


def test_stock_without_key_or_on_error(tmp_path, monkeypatch):
    assert stock.fetch_background("photo", "x", "", tmp_path) is None
    monkeypatch.setattr(stock, "_get", lambda *a: (_ for _ in ()).throw(RuntimeError("down")))
    assert stock.fetch_background("video", "x", "KEY", tmp_path, log=lambda *_: None) is None


# ---------- facebook ----------
class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def _next(self, method, url, **kw):
        self.calls.append((method, url, kw))
        return self.responses.pop(0)

    def get(self, url, **kw):
        return self._next("GET", url, **kw)

    def post(self, url, **kw):
        if "data" in kw and hasattr(kw["data"], "read"):
            kw["data"] = kw["data"].read()
        return self._next("POST", url, **kw)


def test_whoami_rejects_user_token():
    s = FakeSession([FakeResp(200, {"id": "999", "name": "Juan"})])
    with pytest.raises(facebook.FacebookError, match="not Page 123"):
        facebook.FacebookPage("123", "tok", session=s).whoami()


def test_expired_token_message():
    s = FakeSession([FakeResp(400, {"error": {"message": "Session has expired", "code": 190}})])
    with pytest.raises(facebook.FacebookError, match="get_page_token.py"):
        facebook.FacebookPage("123", "tok", session=s).post_text("hi")


def test_post_photo_and_text():
    s = FakeSession([FakeResp(200, {"id": "1_2"}), FakeResp(200, {"id": "p", "post_id": "123_9"})])
    page = facebook.FacebookPage("123", "tok", session=s)
    assert page.post_text("hello") == "1_2"
    assert s.calls[0][1].endswith("/v24.0/123/feed")
    img = Path(__file__)
    assert page.post_photo(img, "cap") == "123_9"
    assert s.calls[1][2]["data"]["message"] == "cap"


def test_post_reel_three_phases(tmp_path):
    video = tmp_path / "r.mp4"
    video.write_bytes(b"x" * 1234)
    s = FakeSession([
        FakeResp(200, {"video_id": "V1", "upload_url": "https://rupload.facebook.com/video-upload/v24.0/V1"}),
        FakeResp(200, {"success": True}),
        FakeResp(200, {"success": True}),
        FakeResp(200, {"status": {"video_status": "processing"}}),
        FakeResp(200, {"status": {"video_status": "ready"}}),
    ])
    vid = facebook.FacebookPage("123", "tok", session=s).post_reel(video, "desc", sleep=lambda s: None)
    assert vid == "V1"
    start, upload, finish = s.calls[0], s.calls[1], s.calls[2]
    assert start[2]["data"]["upload_phase"] == "start"
    assert upload[1].startswith("https://rupload.facebook.com/")
    assert upload[2]["headers"]["file_size"] == "1234" and upload[2]["headers"]["Authorization"] == "OAuth tok"
    assert upload[2]["data"] == b"x" * 1234
    assert {"upload_phase": "finish", "video_id": "V1", "video_state": "PUBLISHED"}.items() <= finish[2]["data"].items()


def test_reel_processing_error():
    s = FakeSession([FakeResp(200, {"video_id": "V1"}), FakeResp(200, {"success": True}),
                     FakeResp(200, {"success": True}), FakeResp(200, {"status": {"video_status": "error"}})])
    with pytest.raises(facebook.FacebookError, match="could not process"):
        facebook.FacebookPage("123", "tok", session=s).post_reel(Path(__file__), "d", sleep=lambda s: None)


# ---------- main ----------
def test_choose_format_rotates_daily():
    d = dt.date(2026, 12, 15)
    got = [main.choose_format(["reel", "image", "text"], d + dt.timedelta(days=i)) for i in range(3)]
    assert sorted(got) == ["image", "reel", "text"]


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "HISTORY", tmp_path / "history.json")
    monkeypatch.setattr(main, "OUTPUT", tmp_path / "output")
    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(main, "load_page_config", lambda: cfg(formats=["image"]))
    monkeypatch.setattr(main, "write_post", lambda *a, **k: writer.clean_post(POST, cfg()))
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("FB_PAGE_ID", "123")
    monkeypatch.setenv("FB_PAGE_TOKEN", "tok")
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    return tmp_path


def test_dry_run_makes_files_but_posts_nothing(sandbox, monkeypatch):
    monkeypatch.setattr(main, "FacebookPage", lambda *a: pytest.fail("must not touch Facebook"))
    r = main.run(dry_run=True, today=dt.date(2026, 12, 15), log=lambda *_: None)
    out = sandbox / "output" / "2026-12-15-image"
    assert (out / "post.jpg").exists() and (out / "caption.txt").read_text().startswith("Kaya mo")
    assert r["post_id"] is None and not (sandbox / "history.json").exists()


def test_real_run_posts_and_records_history(sandbox, monkeypatch):
    posted = {}

    class Page:
        def __init__(self, *a): pass
        def whoami(self): return {"id": "123", "name": "Test Page"}
        def post_photo(self, img, cap):
            posted["img"], posted["cap"] = img, cap
            return "123_1"

    monkeypatch.setattr(main, "FacebookPage", Page)
    main.run(today=dt.date(2026, 12, 15), log=lambda *_: None)
    assert posted["img"].name == "post.jpg" and "#ipon" in posted["cap"]
    hist = json.loads((sandbox / "history.json").read_text())
    assert hist[-1]["post_id"] == "123_1" and hist[-1]["title"] == POST["title"]
