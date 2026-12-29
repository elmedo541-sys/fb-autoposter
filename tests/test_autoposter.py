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
    "background_query": "coins jar",
    "cast": [{"id": "Jun", "gender": "male", "age": "adult", "skin": "medium", "hair": "bowl",
              "hat": "none", "shirt": "#4A78B5"},
             {"id": "lisa", "gender": "female", "age": "adult", "skin": "light", "hair": "long",
              "hat": "none", "shirt": "not-a-color"}],
    "beats": [
        {"shot": "scene", "background": "block_house", "characters": [{"id": "jun", "expression": "sad", "pose": "stand", "prop": "box"}],
         "pill": "OFW walang ipon", "sign": "Part 1", "sign_style": "stamp", "narration": "Naaalala mo pa ba si Jun? 🤔", "highlight": ["Jun"]},
        {"shot": "teleport", "background": "moon_base", "characters": [{"id": "ghost", "expression": "happy", "pose": "wave", "prop": "none"}],
         "narration": "Sampung taon sa Saudi.", "highlight": []},
        {"shot": "rule", "rule_number": "2", "rule_title": "Budget", "rule_visual": "list", "list_title": "Budget ng padala",
         "list_items": [{"label": "Pagkain", "amount": "₱15,000"}, {"label": "Kabuuan", "amount": "₱15,000", "total": True}],
         "characters": [], "narration": "Rule number two, hatiin ang padala.", "highlight": ["hatiin"]},
        {"shot": "rule", "rule_number": 1, "rule_title": "Magtabi muna", "rule_visual": "jar", "jar_fill": 7, "big_text": "₱15,000 / buwan",
         "characters": [], "narration": "Magtabi muna bago gumastos.", "highlight": ["magtabi"]},
        {"shot": "call", "top_place": "Saudi", "bottom_place": "Pinas", "speaker": "lisa", "bubble": "Jun, pautang naman!",
         "characters": [{"id": "jun", "expression": "worried", "pose": "stand", "prop": "phone"},
                        {"id": "lisa", "expression": "happy", "pose": "stand", "prop": "phone"}],
         "narration": "Tumawag ang pinsan niya.", "highlight": ["tumawag"]},
        {"shot": "rule", "rule_number": 3, "rule_title": "Tumanggi", "rule_visual": "stop", "big_text": "HINDI",
         "characters": [{"id": "lisa", "expression": "sad", "pose": "stand", "prop": "none"}], "narration": "Matutong tumanggi.", "highlight": []},
        {"shot": "scene", "background": "room", "closeup": True, "characters": [{"id": "jun", "expression": "surprised", "pose": "stand", "prop": "none"}],
         "narration": "Ang mahalaga, may natitira.", "highlight": ["natitira"]},
        {"shot": "ending", "characters": [{"id": "jun", "expression": "happy", "pose": "wave", "prop": "suitcase"}],
         "sign": "Abangan ang part 2!", "sign_style": "banner", "narration": "I-share mo ito!", "highlight": ["i-share"]},
        {"shot": "scene", "characters": [], "narration": ""},
    ],
}


def cfg(**kw):
    base = dict(page_name="Test Page", topic="money tips", reel_beats=8)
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
    assert load_secrets(require_facebook=False).gemini_model == "gemini-3.5-flash-lite"


# ---------- writer ----------
def test_clean_post_normalises_hashtags():
    p = writer.clean_post(POST, cfg(max_hashtags=5))
    assert p["hashtags"] == ["#ipon", "#peratips"]
    assert writer.full_caption(p).endswith("#ipon #peratips")
    assert "scenes" not in p and p["headline"]


def test_clean_reel_beats():
    p = writer.clean_post(POST, cfg(), "reel")
    assert [c["id"] for c in p["cast"]] == ["jun", "lisa"]
    assert p["cast"][1]["shirt"] == "#4A78B5"            # bad color replaced
    assert len(p["beats"]) == 8                           # empty narration dropped
    b = p["beats"][1]
    assert (b["shot"], b["background"], b["characters"]) == ("scene", "grass", [])  # unknown values replaced
    assert p["beats"][2]["rule_number"] == 2 and p["beats"][2]["list_items"][1]["total"] is True
    assert p["beats"][3]["jar_fill"] == 1.0
    assert p["beats"][6]["closeup"] is True
    with pytest.raises(writer.WriterError, match="too short"):
        writer.clean_post(dict(POST, beats=POST["beats"][:3]), cfg(), "reel")


def test_long_narration_is_split_and_ending_added():
    raw = dict(POST, beats=[b for b in POST["beats"] if b.get("shot") != "ending"])
    raw["beats"][0] = dict(raw["beats"][0], narration="Naaalala mo pa ba si Jun, ang OFW sa Saudi na walang naipon? "
                           "Sampung taon siyang nagtrabaho doon, pero pag-uwi niya, wala siyang kahit isang piso sa bangko.")
    p = writer.clean_post(raw, cfg(), "reel")
    assert p["beats"][0]["narration"].endswith("naipon?") and p["beats"][0]["sign"] == ""  # AI's "Part 1" removed
    assert len(p["beats"][1]["narration"].split()) <= 18
    assert p["beats"][-1]["shot"] == "ending"
    raw2 = dict(POST, beats=[b for b in POST["beats"] if b.get("shot") != "rule"] * 2)
    with pytest.raises(writer.WriterError, match="no RULE"):
        writer.clean_post(raw2, cfg(), "reel")


def test_gemini_cut_off_answer_is_retried(monkeypatch):
    answers = [FakeResp(200, {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "{"}]}}]}),
               FakeResp(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(POST)}]}}]})]
    monkeypatch.setattr(writer.requests, "post", lambda *a, **k: answers.pop(0))
    assert writer.write_post(cfg(), "reel", "K", "m", [], "x", sleep=lambda s: None)["beats"]


def test_reel_uses_no_schema_but_a_format_in_the_prompt(monkeypatch):
    # a big story schema made Gemini answer HTTP 400 "too many states", so reels must send none
    assert writer.schema_for("reel") is None
    assert writer.schema_for("image")["properties"]["headline"]
    fmt = writer.reel_format()
    example = json.loads(fmt.splitlines()[1])
    assert len(writer.clean_beats(example, cfg())[1]) == 9   # the example itself is valid
    assert "saudi" in fmt and "wood" not in fmt.split("background:")[1].splitlines()[0]
    sent = {}

    def fake_post(url, json, timeout, headers):
        sent.update(json)
        return FakeResp(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": "```json\n" + __import__("json").dumps(POST) + "\n```"}]}}]})

    monkeypatch.setattr(writer.requests, "post", fake_post)
    p = writer.write_post(cfg(), "reel", "K", "m", [], "x", sleep=lambda s: None)
    assert p["beats"] and "responseSchema" not in sent["generationConfig"]
    assert "Allowed values" in sent["contents"][0]["parts"][0]["text"]


def test_reel_prompt_has_story_flow():
    prompt = writer.build_prompt(cfg(), "reel", [], "2026-12-16")
    assert "THREE RULES" in prompt and "HOOK" in prompt and "MUST write all" in prompt


def test_old_page_yaml_keys_still_work(tmp_path):
    p = tmp_path / "page.yaml"
    p.write_text("page_name: a\ntopic: b\nreel_slides: 5\nseconds_per_slide: 4.5\nreel_scenes: 6\n")
    assert load_page_config(p).reel_beats == 26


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
        if "gemini-3.5-flash-lite" in url:
            return FakeResp(429, {"error": "quota"})
        if "gemini-old" in url:
            return FakeResp(404, {"error": "no longer available to new users"})
        return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(POST)}]}}]})

    monkeypatch.setattr(writer.requests, "post", fake_post)
    p = writer.write_post(cfg(), "reel", "KEY", "gemini-old", [], "2026-12-15", retries=1, sleep=lambda s: None)
    assert p["title"] == POST["title"] and p["beats"]
    names = [u.split("/models/")[1].split(":")[0] for u in calls]
    # retired model: no retry; 429: retried once; then the next free model
    assert names == ["gemini-old", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash"]


def test_write_post_bad_key_fails_fast(monkeypatch):
    monkeypatch.setattr(writer.requests, "post", lambda *a, **k: FakeResp(400, {"error": "API key not valid"}))
    with pytest.raises(writer.WriterError, match="GEMINI_API_KEY is not valid"):
        writer.write_post(cfg(), "text", "BAD", "gemini-3.5-flash-lite", [], "x", sleep=lambda s: None)


# ---------- rendering ----------
def test_drawable_strips_emoji_keeps_peso():
    assert drawable("Ipon ₱20 🤔💪 ngayon!") == "Ipon ₱20 ngayon!"


def test_feed_image(tmp_path):
    from PIL import Image
    from autoposter.render import render_feed_image
    out = render_feed_image(POST, "Test Page", ["#111111", "#222222", "#FFC93C"], tmp_path / "a.jpg")
    assert Image.open(out).size == (1080, 1350)


def _probe(path):
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height",
                            "-show_entries", "format=duration", "-of", "json", str(path)],
                           capture_output=True, text=True, check=True)
    return json.loads(probe.stdout)


def test_story_reel_with_voice(tmp_path):
    from autoposter.video import make_reel
    post = writer.clean_post(POST, cfg(), "reel")

    def fake_tts(text, voice, rate, out, log=print):
        if "Saudi" in text:
            return None  # one beat's voice fails: it must still get its length from the words
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=1.5", str(out)], check=True)
        return out

    out = make_reel(post, tmp_path, voice="fil-PH-AngeloNeural", log=lambda *_: None, tts=fake_tts)
    info = _probe(out)
    v = [s for s in info["streams"] if s["codec_name"] == "h264"][0]
    assert (v["width"], v["height"]) == (1080, 1920)
    assert any(s["codec_name"] == "aac" for s in info["streams"])
    from autoposter.video import MIN_BEAT, PAD
    # 7 voiced beats of ~1.5 s (+ mp3 padding) + PAD, one unvoiced beat timed from its 4 words
    expected = 7 * (1.5 + PAD) + max(MIN_BEAT, 4 / 2.6 + PAD)
    assert abs(float(info["format"]["duration"]) - expected) < 0.5


def test_captions_follow_voice_word_times():
    from autoposter.video import chunk_times, chunk_words
    chunks = chunk_words("Naaalala mo pa ba si Jun? Sampung taon sa Saudi.")
    assert [" ".join(c) for c in chunks] == ["Naaalala mo pa", "ba si Jun?", "Sampung taon sa", "Saudi."]
    times = [(0.1, "Naaalala"), (0.6, "mo"), (0.8, "pa"), (1.0, "ba"), (1.2, "si"), (1.4, "Jun"),
             (2.0, "Sampung"), (2.4, "taon"), (2.7, "sa"), (2.9, "Saudi")]
    assert chunk_times(chunks, 3.5, times) == [0.1, 1.0, 2.0, 2.9]
    prop = chunk_times(chunks, 3.5, [])
    assert prop[0] == 0 and prop == sorted(prop) and prop[-1] < 3.5


def test_cartoon_draws_every_option():
    from autoposter import cartoon
    for bg in cartoon.BACKGROUNDS:
        assert cartoon.background(bg).size == (1080, 1920)
    for i, e in enumerate(cartoon.EXPRESSIONS):
        spr = cartoon.character_sprite({"gender": "female" if i % 2 else "male", "hat": cartoon.HATS[i % 3],
                                        "hair": cartoon.HAIR_STYLES[i % 6], "age": ("child", "adult", "old")[i % 3]},
                                       e, cartoon.POSES[i % 5], cartoon.PROPS[i % 5], i % 2 == 0, i % 3 == 0)
        assert spr.mode == "RGBA" and spr.getbbox()
    assert cartoon.caption(["₱900,000", "LANG"], {"₱900000"}).getbbox()


def test_voice_falls_back_to_google(tmp_path, monkeypatch):
    from autoposter import voice

    async def broken(*a):
        raise OSError("edge down")

    def fake_google(text, lang, out):
        assert lang == "fil"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", str(out)], check=True)

    monkeypatch.setattr(voice, "_speak", broken)
    monkeypatch.setattr(voice, "google_tts", fake_google)
    assert voice.speak("Kumusta", "fil-PH-BlessicaNeural", "+0%", tmp_path / "v.mp3", log=lambda *_: None, backup=True)
    assert voice.speak("Kumusta", "fil-PH-AngeloNeural", "+0%", tmp_path / "w.mp3", log=lambda *_: None) is None
    assert voice._chunks("a " * 200, 50)[0] == ("a " * 25).strip()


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
    out = next((sandbox / "output").glob("2026-12-15-*-image"))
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


def test_item_is_shown_for_what_the_sentence_says():
    from autoposter import writer
    assert writer.guess_item("Binuksan niya ang wallet niya") == "wallet"
    assert writer.guess_item("May flash sale sa Shopee") == "phone"
    assert writer.guess_item("Nagkuwentuhan sila") == ""
    from autoposter import video3d
    item = video3d.choose_loop({"id": "a", "item": "wallet"}, True)[1]
    assert item in ("wallet", "talk")


def test_item_cards_exist_for_every_item():
    from autoposter import actor3d, writer
    for item in writer.ITEMS:
        assert actor3d.has_prop(item), item
        assert actor3d.item_card(item).width > 100
