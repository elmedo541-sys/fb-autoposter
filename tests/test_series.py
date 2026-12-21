import random

from autoposter import series, writer
from autoposter.config import PageConfig
from tests.test_autoposter import POST


def cfg(**kw):
    return PageConfig(**dict(dict(page_name="P", topic="money", reel_beats=8), **kw))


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
