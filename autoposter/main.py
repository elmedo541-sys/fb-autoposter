"""Daily run: pick format -> write with Gemini -> render image/reel -> post to the Page -> remember it."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

from . import stock
from .config import FORMATS, ROOT, ConfigError, load_page_config, load_secrets
from .facebook import FacebookError, FacebookPage
from .render import render_feed_image
from .video import VideoError, make_reel
from .writer import WriterError, full_caption, write_post

HISTORY = ROOT / "history.json"
OUTPUT = ROOT / "output"
PH_TZ = dt.timezone(dt.timedelta(hours=8))


def load_history(path: Path | None = None) -> list[dict]:
    path = path or HISTORY
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
    return []


def save_history(entries: list[dict], path: Path | None = None) -> None:
    path = path or HISTORY
    path.write_text(json.dumps(entries[-365:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def choose_format(formats: list[str], today: dt.date) -> str:
    return formats[today.toordinal() % len(formats)]


def run(fmt: str | None = None, dry_run: bool = False, today: dt.date | None = None, log=print) -> dict:
    cfg = load_page_config()
    secrets = load_secrets(require_facebook=not dry_run)
    today = today or dt.datetime.now(PH_TZ).date()
    fmt = fmt or choose_format(cfg.formats, today)
    history = load_history()
    log(f"Page: {cfg.page_name} | date {today} | format: {fmt}{' | DRY RUN' if dry_run else ''}")

    page = None
    if not dry_run:
        page = FacebookPage(secrets.fb_page_id, secrets.fb_page_token, secrets.graph_version)
        log(f"Facebook token OK for Page: {page.whoami()['name']}")

    post = write_post(cfg, fmt, secrets.gemini_api_key, secrets.gemini_model,
                      [h["title"] for h in history], today.isoformat())
    caption = full_caption(post)
    log(f"Idea: {post['title']}")

    workdir = OUTPUT / f"{today.isoformat()}-{fmt}"
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    (workdir / "post.json").write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    (workdir / "caption.txt").write_text(caption, encoding="utf-8")

    media = None
    if fmt == "image":
        photo = stock.fetch_background("photo", post["background_query"], secrets.pexels_api_key, workdir, log)
        media = render_feed_image(post, cfg.page_name, cfg.colors, workdir / "post.jpg", photo)
    elif fmt == "reel":
        bg_video = stock.fetch_background("video", post["background_query"], secrets.pexels_api_key, workdir, log)
        media = make_reel(post, cfg.page_name, cfg.colors, cfg.seconds_per_slide, workdir,
                          bg_video=bg_video, music_dir=ROOT / "music", log=log)
    if media:
        log(f"Made {media.relative_to(ROOT)}")

    result = {"date": today.isoformat(), "format": fmt, "title": post["title"], "post_id": None}
    if dry_run:
        log(f"Dry run: nothing posted. Look in {workdir.relative_to(ROOT)}")
        return result

    assert page is not None
    if fmt == "text":
        result["post_id"] = page.post_text(caption)
    elif fmt == "image":
        result["post_id"] = page.post_photo(media, caption)
    else:
        result["post_id"] = page.post_reel(media, caption)
    log(f"Posted! id {result['post_id']}")
    history.append(result)
    save_history(history)
    return result


def cli(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="autoposter", description="Post to a Facebook Page automatically.")
    ap.add_argument("--format", choices=FORMATS, help="force a format instead of the daily rotation")
    ap.add_argument("--dry-run", action="store_true", help="make the post but do not publish it")
    ap.add_argument("--check", action="store_true", help="only check that the Facebook token works")
    args = ap.parse_args(argv)
    try:
        if args.check:
            s = load_secrets(require_facebook=True)
            info = FacebookPage(s.fb_page_id, s.fb_page_token, s.graph_version).whoami()
            print(f"OK: token can post to '{info['name']}' ({info['id']})")
            return 0
        run(args.format, args.dry_run)
        return 0
    except (ConfigError, WriterError, FacebookError, VideoError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
