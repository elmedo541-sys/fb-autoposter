import random

from autoposter import series, writer
from autoposter.config import PageConfig
from tests.test_autoposter import POST


def cfg(**kw):
    return PageConfig(**dict(dict(page_name="P", topic="money", reel_beats=8, reel_style="story"), **kw))


CAST = [{"id": "jun", "gender": "male", "age": "adult", "skin": "dark", "hair": "curly", "hat": "cap", "shirt": "#C8504A"}]


def test_new_series_avoids_recent_people_and_lessons():
    hist = [{"format": "reel", "series": f"S{i}", "part": 3, "parts": 3, "character": c, "lesson": l}
            for i, (c, l) in enumerate(zip(series.CHARACTERS[:10], series.LESSONS[:10]))]
    for seed in range(30):
        p = series.plan_next(hist, cfg(), random.Random(seed))
        assert p["part"] == 1 and p["series"] == ""
        assert p["character"] not in series.CHARACTERS[:10] and p["lesson"] not in series.LESSONS[:10]


def test_series_continues_until_last_part():
    hist = [{"format": "reel", "series": "RIDER NA BAON SA UTANG", "part": 1, "parts": 3, "character": "delivery rider",
             "lesson": "utang", "cast": CAST, "summary": "Si Jun ay baon sa utang.", "title": "t"},
            {"format": "image", "title": "x"}]
    p = series.plan_next(hist, cfg())
    assert (p["series"], p["part"], p["parts"], p["cast"]) == ("RIDER NA BAON SA UTANG", 2, 3, CAST)
    assert p["story_so_far"] == ["Part 1: Si Jun ay baon sa utang."]
    hist.append(dict(hist[0], part=3))
    assert series.plan_next(hist, cfg())["part"] == 1          # finished: a new story starts
    assert series.plan_next(hist[:1], cfg(series_parts=1))["part"] == 1


def test_prompt_for_new_and_continued_parts():
    new = {"series": "", "part": 1, "parts": 3, "character": "jeepney driver", "lesson": "emergency fund",
           "cast": [], "story_so_far": []}
    p = writer.build_prompt(cfg(), "reel", [], "d", new)
    assert "jeepney driver" in p and "PART 1 of 3" in p and "CLIFFHANGER" in p and "RULE #1" in p
    assert "OFW WALANG IPON" not in p and "do not copy" in writer.reel_format()
    cont = dict(new, series="DRIVER NA WALANG IPON", part=3, cast=CAST, story_so_far=["Part 1: a", "Part 2: b"])
    p = writer.build_prompt(cfg(), "reel", [], "d", cont)
    assert "RECAP" in p and "Part 2: b" in p and '"curly"' in p and "CLIFFHANGER" not in p and "RESULT" in p


def test_apply_plan_numbers_parts_and_keeps_cast():
    plan = {"series": "RIDER NA BAON SA UTANG", "part": 2, "parts": 3, "character": "rider", "lesson": "utang",
            "cast": [dict(CAST[0], id="jun")], "story_so_far": []}
    p = writer.clean_post(dict(POST, series_title="IBA"), cfg(), "reel", plan)
    first, last = p["beats"][0], p["beats"][-1]
    assert (first["sign"], first["sign_style"], first["pill"]) == ("PART 2", "stamp", "RIDER NA BAON SA UTANG")
    assert last["sign"] == "ABANGAN ANG PART 3!"
    assert next(c for c in p["cast"] if c["id"] == "jun")["hair"] == "curly"   # look kept from part 1
    assert p["series"] == "RIDER NA BAON SA UTANG" and (p["part"], p["parts"]) == (2, 3)
    final = writer.clean_post(POST, cfg(), "reel", dict(plan, part=3))
    assert final["beats"][-1]["sign"] == "" and final["beats"][0]["sign"] == "PART 3"
    single = writer.clean_post(POST, cfg(), "reel", dict(plan, series="", part=1, parts=1, cast=[]))
    assert single["beats"][0]["sign"] == "" and single["series"]


def test_storyline_outline_is_written_and_reused(monkeypatch):
    import json
    from autoposter import writer
    from autoposter.config import PageConfig
    from tests.test_autoposter import FakeResp
    arc = {"logline": "A rider learns to save.", "hero": "Nonoy, 28, rider", "want": "own motorbike",
           "flaw": "spends on sabong", "parts": [
               {"part": 1, "title": "Ubos", "beginning": "b1", "problem": "p1", "twist": "t1", "ending": "e1"},
               {"part": 2, "title": "Tukso", "beginning": "b2", "problem": "p2", "twist": "t2", "ending": "e2"},
               {"part": 3, "title": "Panalo", "beginning": "b3", "problem": "p3", "twist": "t3", "ending": "e3"},
               {"part": 9, "beginning": "extra", "problem": "", "twist": "", "ending": ""}]}
    sent = []

    def fake_post(url, json, timeout, headers):
        sent.append(json)
        return FakeResp(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": __import__("json").dumps(arc)}]}}]})

    monkeypatch.setattr(writer.requests, "post", fake_post)
    c = PageConfig(page_name="X", topic="pera")
    plan = {"series": "", "part": 1, "parts": 3, "character": "rider", "lesson": "ipon muna", "cast": []}
    out = writer.write_outline(c, plan, "K", "m", sleep=lambda s: None, log=lambda *_: None)
    assert len(out["parts"]) == 3 and out["parts"][2]["ending"] == "e3"
    assert "responseSchema" in sent[0]["generationConfig"]
    plan2 = dict(plan, part=2, arc=out, series="RIDER")
    text = "\n".join(writer.reel_instructions(c, plan2))
    assert "THE PLOT OF THIS PART 2" in text and '"p2"' in text and "STORY OUTLINE" in text
    assert "NEW EVENT" in text


def test_outline_failure_is_not_fatal(monkeypatch):
    from autoposter import writer
    from autoposter.config import PageConfig
    from tests.test_autoposter import FakeResp
    monkeypatch.setattr(writer.requests, "post", lambda *a, **k: FakeResp(503, {"error": "busy"}))
    plan = {"series": "", "part": 1, "parts": 3, "character": "rider", "lesson": "x", "cast": []}
    assert writer.write_outline(PageConfig(page_name="X", topic="y"), plan, "K", "m",
                                sleep=lambda s: None, log=lambda *_: None) == {}


def test_next_part_keeps_the_storyline():
    from autoposter import series
    from autoposter.config import PageConfig
    hist = [{"format": "reel", "series": "S", "part": 1, "parts": 3, "arc": {"logline": "L", "parts": []}}]
    assert series.plan_next(hist, PageConfig(page_name="X", topic="y", reel_style="story"))["arc"]["logline"] == "L"


def test_tips_mode_and_mix():
    from autoposter import series, writer
    from autoposter.config import PageConfig
    tips = PageConfig(page_name="X", topic="y")
    unfinished = [{"format": "reel", "series": "S", "part": 1, "parts": 3, "style": "story"}]
    p = series.plan_next(unfinished, tips)
    assert p["style"] == "tips" and p["parts"] == 1
    assert p["lesson"] in series.TIP_TOPICS + series.TALK_TOPICS + series.DISKARTE_TOPICS + series.INSPIRE_THEMES
    text = "\n".join(writer.reel_instructions(tips, p))
    assert ("MONEY" in text or "INSPIRATIONAL" in text) and p["character"] in text
    mix = PageConfig(page_name="X", topic="y", reel_style="mix")
    assert series.plan_next([{"format": "reel", "series": "T", "part": 1, "parts": 1, "style": "tips"}], mix)["style"] == "story"
    assert series.plan_next([{"format": "reel", "series": "S", "part": 3, "parts": 3, "style": "story"}], mix)["style"] == "tips"


def test_tips_post_gets_tip_badges_and_actions():
    import json
    from autoposter import writer
    from tests.test_autoposter import POST, cfg
    raw = json.loads(json.dumps(POST))
    raw["beats"][0]["characters"][0]["action"] = "walk_in"
    raw["beats"][1]["characters"] = []
    raw["beats"].insert(1, {"shot": "compare", "characters": [{"id": "jun", "action": "give"}, {"id": "jun", "action": "count"}],
                            "narration": "Mali vs tama.", "top_label": "MALI", "bottom_label": "TAMA"})
    plan = {"style": "tips", "series": "", "part": 1, "parts": 1, "lesson": "ipon"}
    p = writer.clean_post(raw, cfg(), "reel", plan)
    assert p["beats"][0]["characters"][0]["action"] == "walk_in"
    assert [c["id"] for c in p["beats"][1]["characters"]] == ["jun", "jun"]
    assert all(b.get("rule_label") == "TIP" for b in p["beats"] if b["shot"] == "rule")
    assert p["style"] == "tips" and not p["beats"][0]["sign"].startswith("PART")


def test_reel_kinds_rotate():
    import random
    from autoposter import series, writer
    from autoposter.config import PageConfig
    c = PageConfig(page_name="X", topic="y")
    hist, kinds = [], []
    rnd = random.Random(3)
    for _ in range(16):
        p = series.plan_next(hist, c, rnd)
        kinds.append(p["kind"])
        text = "\n".join(writer.reel_instructions(c, p))
        assert {"inspire": "INSPIRATIONAL STORY", "tips": "MONEY TIPS", "talk": "MONEY TALK", "diskarte": "MONEY DISKARTE"}[p["kind"]] in text
        hist.append({"format": "reel", "style": "tips", "kind": p["kind"], "lesson": p["lesson"], "series": "t"})
    assert set(kinds) == {"inspire", "tips", "talk", "diskarte"}
    assert all(a != b for a, b in zip(kinds, kinds[1:]))


def test_inspiration_story_needs_no_rules_and_is_marked_fiction():
    import json
    raw = json.loads(json.dumps(POST))
    raw["beats"] = [dict(b, shot="scene") if b["shot"] == "rule" else b for b in raw["beats"]]
    c = cfg(reel_style="tips")
    plan = series.plan_next([], c, random.Random(1), kind="inspire")
    assert plan["character"] in series.INSPIRE_PEOPLE and plan["lesson"] in series.INSPIRE_THEMES and plan["parts"] == 1
    p = writer.clean_post(raw, c, "reel", plan)
    assert p["kind"] == "inspire" and writer.FICTION_NOTE in p["caption"]
    assert not any(b["shot"] == "rule" for b in p["beats"])


def test_reel_kinds_setting_limits_rotation():
    c = cfg(reel_style="tips", reel_kinds=["inspire"])
    hist = [{"format": "reel", "style": "tips", "kind": "inspire", "series": "t"}]
    assert series.plan_next(hist, c)["kind"] == "inspire"


def test_timeouts_count_as_busy_and_get_a_second_round(monkeypatch):
    import json
    import requests
    from tests.test_autoposter import FakeResp
    calls, waits = [], []

    def fake_post(*a, **k):
        calls.append(1)
        if waits.count(120):
            return FakeResp(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(POST)}]}}]})
        if len(calls) % 3 == 0:
            raise requests.ReadTimeout("Read timed out. (read timeout=180)")
        return FakeResp(503, {"error": "busy"})

    monkeypatch.setattr(writer.requests, "post", fake_post)
    post = writer.write_post(cfg(), "reel", "K", "m", [], "d", sleep=waits.append, log=lambda *_: None)
    assert post["title"] and 120 in waits


def test_hashtags_inside_the_caption_are_not_doubled():
    p = writer.clean_post(dict(POST, caption="Kwento ni Ana. #1 sa sipag!\n#Pera #Ipon", hashtags=["#Pera"]), cfg(), "reel",
                          {"part": 1, "parts": 1})
    assert writer.full_caption(p).count("#Pera") == 1 and p["caption"].endswith("#1 sa sipag!")


def test_page_settings_make_every_second_reel_an_inspiration_story():
    from autoposter.config import load_page_config
    c, rnd, hist = load_page_config(), random.Random(5), []
    for _ in range(12):
        p = series.plan_next(hist, c, rnd)
        hist.append({"format": "reel", "style": "tips", "kind": p["kind"], "lesson": p["lesson"], "series": "t"})
    kinds = [h["kind"] for h in hist]
    assert kinds[::2] == ["inspire"] * 6 and "inspire" not in kinds[1::2] and len(set(kinds)) >= 3
