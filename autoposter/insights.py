"""Reads how the Page's reels are doing (read-only)."""
from __future__ import annotations

from .facebook import FacebookError, FacebookPage, _check

INSIGHT_METRICS = ("blue_reels_play_count", "fb_reels_total_plays", "post_video_social_actions",
                   "post_video_likes_by_reaction_type")


def _get(page: FacebookPage, path: str, **params) -> dict:
    return _check(page.http.get(f"{page.base}/{path}", params=dict(params, access_token=page.token), timeout=30), path)


def probe(page: FacebookPage, video_ids: list[str], log=print) -> None:
    """Shows which numbers this token may read. Prints no secrets."""
    try:
        d = _get(page, "debug_token", input_token=page.token)["data"]
        log(f"Token permissions: {', '.join(d.get('scopes', []))} | expires_at={d.get('expires_at')} "
            f"data_access_expires_at={d.get('data_access_expires_at')}")
    except (FacebookError, KeyError) as e:
        log(f"Token permissions: {e}")
    for vid in video_ids:
        for fields in ("views", "likes.summary(true).limit(0)", "comments.summary(true).limit(0)", "created_time,length",
                       "status", "post_id", "is_crossposting_eligible,published"):
            try:
                log(f"{vid} {fields}: {_get(page, vid, fields=fields)}")
            except FacebookError as e:
                log(f"{vid} {fields}: {e}")
        for m in INSIGHT_METRICS:
            try:
                data = _get(page, f"{vid}/video_insights", metric=m).get("data")
                log(f"{vid} {m}: {[(x.get('name'), [v.get('value') for v in x.get('values', [])]) for x in data or []]}")
            except FacebookError as e:
                log(f"{vid} {m}: {e}")
    for edge, fields in (("video_reels", "id,created_time,views"), ("videos", "id,created_time,views"),
                         ("published_posts", "id,created_time,shares"), ("scheduled_posts", "id,scheduled_publish_time")):
        try:
            data = _get(page, f"{page.page_id}/{edge}", fields=fields, limit=12).get("data")
            log(f"{edge}: {data}")
        except FacebookError as e:
            log(f"{edge}: {e}")
