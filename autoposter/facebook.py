"""Publishes to a Facebook Page through the Graph API (free)."""
from __future__ import annotations

import datetime as dt
import time
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com/{v}"
RUPLOAD = "https://rupload.facebook.com/video-upload/{v}/{video_id}"


class FacebookError(Exception):
    pass


def _check(r: requests.Response, what: str) -> dict:
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code >= 400 or "error" in data:
        err = data.get("error", {}) if isinstance(data, dict) else {}
        msg = err.get("message") or r.text[:300]
        hint = ""
        if err.get("code") == 190:
            hint = " (the Page token expired or is wrong: make a new one with get_page_token.py)"
        elif err.get("code") in (10, 200):
            hint = " (missing permission: the token needs pages_manage_posts and pages_read_engagement)"
        raise FacebookError(f"{what} failed: {msg}{hint}")
    return data


class FacebookPage:
    def __init__(self, page_id: str, token: str, version: str = "v24.0", session: requests.Session | None = None):
        self.page_id, self.token, self.version = page_id, token, version
        self.http = session or requests.Session()
        self.base = GRAPH.format(v=version)

    def whoami(self) -> dict:
        r = self.http.get(f"{self.base}/me", params={"fields": "id,name", "access_token": self.token}, timeout=30)
        data = _check(r, "Token check")
        if str(data.get("id")) != str(self.page_id):
            raise FacebookError(
                f"FB_PAGE_TOKEN belongs to '{data.get('name')}' ({data.get('id')}), not Page {self.page_id}. "
                "Use the Page token (not your personal token)."
            )
        return data

    @staticmethod
    def _later(when: dt.datetime | None) -> dict:
        return {"published": "false", "scheduled_publish_time": int(when.timestamp())} if when else {}

    def post_text(self, message: str, when: dt.datetime | None = None) -> str:
        r = self.http.post(f"{self.base}/{self.page_id}/feed",
                           data={"message": message, "access_token": self.token, **self._later(when)}, timeout=60)
        return _check(r, "Text post")["id"]

    def post_photo(self, image: Path, caption: str, when: dt.datetime | None = None) -> str:
        with open(image, "rb") as f:
            r = self.http.post(f"{self.base}/{self.page_id}/photos",
                               data={"message": caption, "access_token": self.token, **self._later(when)},
                               files={"source": (image.name, f, "image/jpeg")}, timeout=180)
        data = _check(r, "Photo post")
        return data.get("post_id") or data["id"]

    def post_reel(self, video: Path, description: str, poll_seconds: int = 300, sleep=time.sleep,
                  when: dt.datetime | None = None, log=print) -> str:
        """when = let Facebook publish it at that time (at least 10 minutes ahead); None = publish now."""
        url = f"{self.base}/{self.page_id}/video_reels"
        start = _check(self.http.post(url, data={"upload_phase": "start", "access_token": self.token},
                                      timeout=60), "Reel start")
        video_id = start["video_id"]
        upload_url = start.get("upload_url") or RUPLOAD.format(v=self.version, video_id=video_id)
        size = video.stat().st_size
        with open(video, "rb") as f:
            r = self.http.post(upload_url, data=f, timeout=600, headers={
                "Authorization": f"OAuth {self.token}", "offset": "0", "file_size": str(size),
                "Content-Type": "application/octet-stream"})
        up = _check(r, "Reel upload")
        if up.get("success") is False:
            raise FacebookError(f"Reel upload failed: {up}")
        state = ({"video_state": "SCHEDULED", "scheduled_publish_time": int(when.timestamp())} if when
                 else {"video_state": "PUBLISHED"})
        _check(self.http.post(url, data={
            "upload_phase": "finish", "video_id": video_id, **state,
            "description": description, "access_token": self.token}, timeout=120),
            "Reel schedule" if when else "Reel publish")
        # Facebook processes the video after "finish"; wait so a processing error is reported, not hidden.
        waited = 0
        while waited <= poll_seconds:
            try:
                status = _check(self.http.get(f"{self.base}/{video_id}", params={
                    "fields": "status", "access_token": self.token}, timeout=30), "Reel status").get("status", {})
            except (FacebookError, requests.RequestException) as e:
                # Facebook already accepted the reel; a status hiccup must not make it look unposted
                log(f"Status not readable yet: {e}")
                status = {}
            state = status.get("video_status")
            if state in ("ready", "published") or status.get("publishing_phase", {}).get("status") == "complete" \
                    or (when and status.get("processing_phase", {}).get("status") == "complete"):
                if when:
                    log(f"Facebook says: {status.get('publishing_phase')}")
                return video_id
            if state == "error" or status.get("processing_phase", {}).get("status") == "error":
                raise FacebookError(f"Facebook could not process the reel: {status}")
            sleep(15)
            waited += 15
        return video_id  # still processing; Facebook will publish it when done
