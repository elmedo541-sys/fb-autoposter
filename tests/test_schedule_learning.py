import datetime as dt
import json
import random
from pathlib import Path

import pytest

from autoposter import facebook, insights, main, schedule, series, writer
from autoposter.config import ConfigError, PageConfig, load_page_config
from tests.test_autoposter import FakeResp, FakeSession

PH = schedule.PH_TZ
TIMES = ["09:00", "12:00", "18:00", "21:00"]
NOW = dt.datetime(2027, 1, 2, 20, 30, tzinfo=PH)


def test_free_slots_skip_booked_and_too_close():
    free = schedule.free_slots(TIMES, [], NOW)   # 21:00 is only 30 minutes away
    assert [f"{s:%d %H:%M}" for s in free] == ["03 09:00", "03 12:00", "03 18:00", "03 21:00"]
    # the same instant written in UTC is the same slot
    hist = [{"publish_at": free[0].astimezone(dt.timezone.utc).isoformat()}, {"title": "old"}]
    assert schedule.free_slots(TIMES, hist, NOW) == free[1:]


def test_reel_is_scheduled_not_published(tmp_path):
    v = tmp_path / "r.mp4"
    v.write_bytes(b"x")
    s = FakeSession([FakeResp(200, {"video_id": "V1"}), FakeResp(200, {"success": True}), FakeResp(200, {"success": True}),
                     FakeResp(200, {"status": {"video_status": "processing", "processing_phase": {"status": "complete"},
                                               "publishing_phase": {"publish_status": "scheduled"}}})])
    vid = facebook.FacebookPage("1", "t", session=s).post_reel(v, "d", sleep=lambda _: None, when=NOW, log=lambda *_: None)
    data = s.calls[2][2]["data"]
    assert vid == "V1" and data["video_state"] == "SCHEDULED" and data["scheduled_publish_time"] == int(NOW.timestamp())


def test_unreadable_status_after_publish_is_not_a_failure():
    bad = FakeResp(400, {"error": {"message": "Object does not exist", "code": 100}})
    s = FakeSession([FakeResp(200, {"video_id": "V1"}), FakeResp(200, {"success": True}), FakeResp(200, {"success": True}),
                     bad, FakeResp(200, {"status": {"video_status": "ready"}})])
    page = facebook.FacebookPage("1", "t", session=s)
    assert page.post_reel(Path(__file__), "d", sleep=lambda _: None, log=lambda *_: None) == "V1"


@pytest.fixture
def queue(tmp_path, monkeypatch):
    made = []
    monkeypatch.setattr(main, "HISTORY", tmp_path / "history.json")
    monkeypatch.setattr(main, "load_page_config", lambda: PageConfig(page_name="P", topic="t", formats=["reel"],
                                                                     post_times=TIMES, learn=False))
    monkeypatch.setattr(main, "load_secrets", lambda **k: None)

    def fake_run(fmt, today, log, kind, when):
        made.append(when)
        main.save_history(main.load_history() + [{"title": "x", "publish_at": when.isoformat()}])

    monkeypatch.setattr(main, "run", fake_run)
    return made


def test_queue_fills_up_then_rests(queue):
    go = lambda: main.fill_queue(log=lambda *_: None, clock=lambda: NOW)
    assert (go(), go(), go()) == (3, 1, 0)
    assert len(set(queue)) == 4 and queue == sorted(queue)


def test_two_runs_a_day_are_enough_for_four_posts(queue):
    for day in range(6):   # GitHub only starts at 15:20 and 01:40, like in December
        for h, m in ((1, 40), (15, 20)):
            t = dt.datetime(2027, 1, 3 + day, h, m, tzinfo=PH)
            main.fill_queue(log=lambda *_: None, clock=lambda: t)
    want = schedule.slots(TIMES, dt.datetime(2027, 1, 3, 9, tzinfo=PH), dt.datetime(2027, 1, 8, 21, tzinfo=PH))
    assert set(want) <= set(queue) and len(queue) == len(set(queue))


def hist(kinds_views, start=dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)):
    return [{"format": "reel", "title": f"T{i}", "kind": k, "lesson": f"L-{k}", "style": "tips",
             "stats": {"views": v, "likes": 0, "comments": 0, "shares": 0,
                       "posted": f"{start + dt.timedelta(hours=12 * i):%Y-%m-%dT%H:%M:%S}+0000"}}
            for i, (k, v) in enumerate(kinds_views)]


def test_better_topics_get_a_bigger_chance_but_others_stay_possible():
    h = hist([("talk", 800), ("tips", 200), ("diskarte", 100)] * 4)
    w = dict(zip(["talk", "tips", "diskarte", "new"], insights.weights(h, "kind", ["talk", "tips", "diskarte", "new"])))
    assert w["talk"] > w["new"] >= w["tips"] * 0.99 > w["diskarte"] >= 0.4
    best, worst = insights.best_and_worst(h)
    assert best == ["T0", "T3", "T6"] and len(worst) == 3
    text = writer.build_prompt(PageConfig(page_name="P", topic="t"), "reel", [], "d",
                               {"style": "tips", "kind": "talk", "lesson": "x", "part": 1, "parts": 1, "best": best, "worst": worst})
    assert "T0; T3; T6" in text


def test_young_reels_and_small_samples_are_not_judged():
    now = dt.datetime.now(dt.timezone.utc)
    assert insights.judged(hist([("talk", 5)] * 10, start=now - dt.timedelta(hours=1))) == []
    assert insights.weights(hist([("talk", 900)] * 3), "kind", ["talk", "tips"]) == [1.0, 1.0]


def test_learning_keeps_every_second_reel_an_inspiration_story():
    c, rnd = load_page_config(), random.Random(2)
    h = hist([("talk", 900), ("inspire", 100), ("tips", 150)] * 4)
    kinds = []
    for _ in range(40):
        p = series.plan_next(h, c, rnd)
        kinds.append(p["kind"])
        h.append({"format": "reel", "style": "tips", "kind": p["kind"], "lesson": p["lesson"], "character": p["character"]})
    assert kinds.count("inspire") == 20 and kinds.count("talk") > kinds.count("tips") > 0


def test_stats_are_read_and_failure_is_harmless():
    h = [{"format": "reel", "title": "a", "post_id": "V1"}, {"format": "reel", "title": "b", "post_id": "gone"}]
    s = FakeSession([
        FakeResp(200, {"data": [{"id": "V1", "post_id": "77", "views": 260, "created_time": "2027-01-01T17:52:46+0000",
                                 "likes": {"data": [], "summary": {"total_count": 2}}}]}),
        FakeResp(200, {"data": [{"id": "1_77", "shares": {"count": 3}}, {"id": "1_78"}]})])
    assert insights.update_stats(facebook.FacebookPage("1", "t", session=s), h, log=lambda *_: None) == 1
    assert h[0]["stats"] == {"views": 260, "likes": 2, "comments": 0, "shares": 3, "posted": "2027-01-01T17:52:46+0000"}
    assert "stats" not in h[1]
    insights.report(h, log=lambda *_: None)
    s = FakeSession([FakeResp(400, {"error": {"message": "no", "code": 200}})])
    assert insights.update_stats(facebook.FacebookPage("1", "t", session=s), h, log=lambda *_: None) == 0


def test_post_times_are_checked(tmp_path):
    p = tmp_path / "page.yaml"
    for bad in ('["9:00"]', "[18:00]", '["25:00"]'):
        p.write_text(f"page_name: A\ntopic: B\npost_times: {bad}\n")
        with pytest.raises(ConfigError, match="post_times"):
            load_page_config(p)
    assert load_page_config().post_times == TIMES
