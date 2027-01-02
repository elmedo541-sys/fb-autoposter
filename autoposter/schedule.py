"""Posting times. GitHub starts its timers late, so reels are made ahead and Facebook publishes them on time."""
from __future__ import annotations

import datetime as dt

PH_TZ = dt.timezone(dt.timedelta(hours=8))
MIN_LEAD = dt.timedelta(minutes=60)    # time to write, draw and upload a reel before its slot
AHEAD = dt.timedelta(hours=30)         # keep this much ready, so a skipped GitHub run leaves no gap
MAX_PER_RUN = 3
FB_MIN = dt.timedelta(minutes=12)      # Facebook refuses times closer than 10 minutes


def slots(post_times: list[str], start: dt.datetime, end: dt.datetime) -> list[dt.datetime]:
    """All posting times (Philippine time) between start and end, in order."""
    start, end = start.astimezone(PH_TZ), end.astimezone(PH_TZ)
    out, day = [], start.date()
    while day <= end.date():
        for t in post_times:
            h, m = map(int, t.split(":"))
            when = dt.datetime.combine(day, dt.time(h, m), PH_TZ)
            if start <= when <= end:
                out.append(when)
        day += dt.timedelta(days=1)
    return sorted(set(out))


def booked(history: list[dict]) -> set[dt.datetime]:
    return {dt.datetime.fromisoformat(h["publish_at"]) for h in history if h.get("publish_at")}


def free_slots(post_times: list[str], history: list[dict], now: dt.datetime) -> list[dt.datetime]:
    taken = booked(history)
    return [s for s in slots(post_times, now + MIN_LEAD, now + AHEAD) if s not in taken]
