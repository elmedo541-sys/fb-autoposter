"""Learns from the Page's own results: reads views, likes, comments and shares of the reels (read-only),
keeps them in history.json and gives topics that did better a bigger chance next time."""
from __future__ import annotations

import datetime as dt
import statistics

import requests

from .facebook import FacebookError, FacebookPage, _check

SETTLE = dt.timedelta(hours=48)   # younger reels are still collecting views, so they are not judged yet
LEARN_FROM = 60                   # newest reels that count
PRIOR = 3                         # a group needs several reels before it moves far from average


def _list(page: FacebookPage, edge: str, fields: str) -> list[dict]:
    r = page.http.get(f"{page.base}/{page.page_id}/{edge}", timeout=60,
                      params={"fields": fields, "limit": 100, "access_token": page.token})
    return _check(r, f"Reading {edge}").get("data", [])


def _total(node: dict, key: str) -> int:
    return int(((node.get(key) or {}).get("summary") or {}).get("total_count") or 0)


def update_stats(page: FacebookPage, history: list[dict], log=print) -> int:
    """Writes the newest numbers into the history entries. Never stops the posting if it fails."""
    try:
        reels = {str(v["id"]): v for v in _list(
            page, "video_reels", "id,post_id,created_time,views,likes.summary(true).limit(0),comments.summary(true).limit(0)")}
    except (FacebookError, requests.RequestException, KeyError, ValueError) as e:
        log(f"Could not read the results of the reels: {e}")
        return 0
    shares: dict[str, int] = {}
    try:
        for p in _list(page, "published_posts", "id,shares"):
            shares[str(p["id"]).split("_")[-1]] = int((p.get("shares") or {}).get("count") or 0)
    except (FacebookError, requests.RequestException, KeyError, ValueError) as e:
        log(f"Could not read the shares: {e}")
    n = 0
    for h in history:
        v = reels.get(str(h.get("post_id")))
        if not v or v.get("views") is None:
            continue
        h["stats"] = {"views": int(v["views"]), "likes": _total(v, "likes"), "comments": _total(v, "comments"),
                      "shares": shares.get(str(v.get("post_id")), (h.get("stats") or {}).get("shares", 0)),
                      "posted": v.get("created_time", "")}
        n += 1
    return n


def score(stats: dict) -> float:
    """Views, plus extra for what shows people cared."""
    return stats["views"] + 10 * stats["likes"] + 20 * stats["comments"] + 30 * stats["shares"]


def _posted(h: dict) -> dt.datetime | None:
    try:
        return dt.datetime.strptime(h["stats"]["posted"], "%Y-%m-%dT%H:%M:%S%z")
    except (KeyError, TypeError, ValueError):
        return None


def judged(history: list[dict], now: dt.datetime | None = None) -> list[tuple[dict, float]]:
    """(entry, result) for settled reels; 1.0 = a usual reel on this Page, 2.0 = twice as good."""
    now = now or dt.datetime.now(dt.timezone.utc)
    old = [h for h in history if h.get("format") == "reel" and (p := _posted(h)) and now - p >= SETTLE][-LEARN_FROM:]
    if len(old) < 5:
        return []
    usual = statistics.median(score(h["stats"]) for h in old)
    return [(h, min(score(h["stats"]) / usual, 4.0)) for h in old] if usual > 0 else []


def weights(history: list[dict], key: str, options: list[str], now: dt.datetime | None = None) -> list[float]:
    """Chance of each option, from how reels with that kind / topic / situation did. Untried ones get 1.0,
    and every option keeps a chance, so the Page goes on trying new things."""
    seen: dict[str, list[float]] = {}
    for h, r in judged(history, now):
        seen.setdefault(h.get(key), []).append(r)
    out = []
    for o in options:
        rs = seen.get(o, [])
        avg = (sum(rs) + PRIOR) / (len(rs) + PRIOR)
        out.append(max(0.4, min(avg ** 2, 3.0)))
    return out


def best_and_worst(history: list[dict], now: dt.datetime | None = None, n: int = 3) -> tuple[list[str], list[str]]:
    ranked = sorted(judged(history, now), key=lambda x: -x[1])
    if len(ranked) < 3 * n:
        return [], []
    return [h["title"] for h, r in ranked[:n] if r > 1.15], [h["title"] for h, r in ranked[-n:] if r < 0.85]


def report(history: list[dict], now: dt.datetime | None = None, log=print) -> None:
    rows = [h for h in history if h.get("stats")]
    log(f"Reels with results: {len(rows)}; settled and used for learning: {len(judged(history, now))}")
    for h in rows[-15:]:
        s = h["stats"]
        log(f"  {s['posted'][:16]} | {h.get('kind') or h.get('style') or '-'} | {h['title']} | views {s['views']}, "
            f"likes {s['likes']}, comments {s['comments']}, shares {s['shares']}")
    groups: dict[str, list[float]] = {}
    for h, r in judged(history, now):
        groups.setdefault(h.get("kind") or h.get("style") or "-", []).append(r)
    for k, rs in sorted(groups.items(), key=lambda x: -sum(x[1]) / len(x[1])):
        log(f"  {k}: {sum(rs) / len(rs):.2f}x the usual result ({len(rs)} reels)")
