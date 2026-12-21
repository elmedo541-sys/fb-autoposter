"""Posts the day's reel to TikTok with the official Content Posting API.

mode "inbox":  the video lands in the creator's TikTok inbox as a draft (scope video.upload); one tap posts it.
mode "direct": the video is published straight away (scope video.publish). TikTok only allows PUBLIC direct
               posts after it has audited the app; before that the API refuses public posts.
"""
from __future__ import annotations

import base64
import os
import time
import urllib.parse
from pathlib import Path

import requests

API = "https://open.tiktokapis.com/v2"
AUTHORIZE = "https://www.tiktok.com/v2/auth/authorize/"
SCOPES = "user.info.basic,video.upload,video.publish"
MAX_SINGLE = 64 * 1024 * 1024


class TikTokError(Exception):
    pass


def authorize_url(client_key: str, redirect_uri: str, state: str = "autoposter") -> str:
    q = {"client_key": client_key, "response_type": "code", "scope": SCOPES,
         "redirect_uri": redirect_uri, "state": state}
    return AUTHORIZE + "?" + urllib.parse.urlencode(q)


def code_from_redirect(url_or_code: str) -> str:
    """Accepts the whole address TikTok sent the browser to, or just the code."""
    s = url_or_code.strip()
    if "code=" in s or "error=" in s:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(s).query)
        if "error" in q:
            raise TikTokError(f"TikTok said: {q.get('error_description', q['error'])[0]}")
        return q["code"][0]
    return s


def _token(data: dict, http=requests) -> dict:
    r = http.post(f"{API}/oauth/token/", data=data, timeout=30,
                  headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        out = r.json()
    except ValueError:
        out = {}
    if r.status_code != 200 or "access_token" not in out:
        msg = out.get("error_description") or out.get("error") or r.text[:200]
        raise TikTokError(f"TikTok login failed: {msg}. Connect TikTok again (README, TikTok step).")
    return out


def exchange_code(client_key: str, client_secret: str, code: str, redirect_uri: str, http=requests) -> dict:
    return _token({"client_key": client_key, "client_secret": client_secret, "code": code,
                   "grant_type": "authorization_code", "redirect_uri": redirect_uri}, http)


def refresh(client_key: str, client_secret: str, refresh_token: str, http=requests) -> dict:
    return _token({"client_key": client_key, "client_secret": client_secret,
                   "grant_type": "refresh_token", "refresh_token": refresh_token}, http)


def save_github_secret(name: str, value: str, gh_token: str, repo: str, http=requests) -> None:
    """Stores a secret in this GitHub repo (needs a token allowed to write Actions secrets)."""
    from nacl import encoding, public

    h = {"Authorization": f"Bearer {gh_token}", "Accept": "application/vnd.github+json",
         "X-GitHub-Api-Version": "2022-11-28"}
    base = f"https://api.github.com/repos/{repo}/actions/secrets"
    r = http.get(f"{base}/public-key", headers=h, timeout=30)
    if r.status_code != 200:
        raise TikTokError(f"GitHub refused to give the secrets key (HTTP {r.status_code}); check GH_SECRETS_TOKEN")
    key = r.json()
    box = public.SealedBox(public.PublicKey(key["key"].encode(), encoding.Base64Encoder()))
    enc = base64.b64encode(box.encrypt(value.encode())).decode()
    r = http.put(f"{base}/{name}", headers=h, json={"encrypted_value": enc, "key_id": key["key_id"]}, timeout=30)
    if r.status_code not in (201, 204):
        raise TikTokError(f"GitHub refused to save {name} (HTTP {r.status_code}); check GH_SECRETS_TOKEN")


class TikTok:
    def __init__(self, access_token: str, http=None):
        self.http = http or requests.Session()
        self.h = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json; charset=UTF-8"}

    def _post(self, path: str, body: dict | None, what: str) -> dict:
        r = self.http.post(f"{API}{path}", json=body or {}, headers=self.h, timeout=60)
        try:
            out = r.json()
        except ValueError:
            out = {}
        err = (out.get("error") or {})
        if r.status_code >= 400 or err.get("code") not in (None, "ok"):
            code = err.get("code") or f"HTTP {r.status_code}"
            hint = {
                "unaudited_client_can_only_post_to_private_accounts":
                    " (TikTok has not approved (audited) the app yet: use tiktok: inbox in page.yaml for now)",
                "privacy_level_option_mismatch": " (this account cannot post publicly from this app)",
                "spam_risk_too_many_posts": " (too many posts today; TikTok limits posts per day)",
                "scope_not_authorized": " (connect TikTok again and allow video posting)",
                "access_token_invalid": " (connect TikTok again)",
            }.get(code, "")
            raise TikTokError(f"{what} failed: {code}: {err.get('message', '')}{hint}")
        return out.get("data") or {}

    def creator_info(self) -> dict:
        return self._post("/post/publish/creator_info/query/", None, "TikTok creator info")

    def _upload(self, upload_url: str, video: Path) -> None:
        size = video.stat().st_size
        r = self.http.put(upload_url, data=video.read_bytes(), timeout=600, headers={
            "Content-Type": "video/mp4", "Content-Length": str(size),
            "Content-Range": f"bytes 0-{size - 1}/{size}"})
        if r.status_code not in (200, 201, 206):
            raise TikTokError(f"TikTok video upload failed: HTTP {r.status_code} {r.text[:200]}")

    def post_video(self, video: Path, caption: str, mode: str = "inbox", ai_label: bool = True,
                   poll_seconds: int = 300, sleep=time.sleep) -> str:
        size = video.stat().st_size
        if size > MAX_SINGLE:
            raise TikTokError("reel is larger than 64 MB")
        source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}
        if mode == "direct":
            info = self.creator_info()
            options = info.get("privacy_level_options") or []
            if "PUBLIC_TO_EVERYONE" not in options:
                raise TikTokError(f"TikTok will not allow a public post yet (allowed: {options}). "
                                  "Until TikTok approves the app, use tiktok: inbox")
            body = {"post_info": {"title": caption[:2200], "privacy_level": "PUBLIC_TO_EVERYONE",
                                  "disable_duet": False, "disable_comment": False, "disable_stitch": False,
                                  "video_cover_timestamp_ms": 1000, "is_aigc": ai_label},
                    "source_info": source}
            data = self._post("/post/publish/video/init/", body, "TikTok post")
        else:
            data = self._post("/post/publish/inbox/video/init/", {"source_info": source}, "TikTok draft")
        publish_id = data["publish_id"]
        self._upload(data["upload_url"], video)
        waited = 0
        while waited <= poll_seconds:
            st = self._post("/post/publish/status/fetch/", {"publish_id": publish_id}, "TikTok status")
            status = st.get("status")
            if status in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
                return publish_id
            if status == "FAILED":
                raise TikTokError(f"TikTok could not process the video: {st.get('fail_reason')}")
            sleep(10)
            waited += 10
        return publish_id  # still processing; TikTok finishes it on its own


def post_from_env(video: Path, caption: str, mode: str, ai_label: bool = True, log=print, http=None) -> str:
    """Daily use on GitHub: refresh the login, keep the new refresh token, post the video."""
    key, secret = os.environ.get("TIKTOK_CLIENT_KEY", ""), os.environ.get("TIKTOK_CLIENT_SECRET", "")
    rt = os.environ.get("TIKTOK_REFRESH_TOKEN", "")
    if not (key and secret and rt):
        raise TikTokError("TikTok secrets missing (TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN)")
    http = http or requests.Session()
    tok = refresh(key, secret, rt, http)
    new_rt = tok.get("refresh_token")
    if new_rt and new_rt != rt:
        gh, repo = os.environ.get("GH_SECRETS_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
        if gh and repo:
            save_github_secret("TIKTOK_REFRESH_TOKEN", new_rt, gh, repo, http)
            log("TikTok login renewed and saved")
        else:
            log("::warning::TikTok gave a new login token but GH_SECRETS_TOKEN is missing, so it was not saved")
    return TikTok(tok["access_token"], http).post_video(video, caption, mode, ai_label)


def connect_cli() -> int:
    """Used by the "Connect TikTok" workflow: no address -> print the sign-in link; address -> save the login."""
    key, secret = os.environ.get("TIKTOK_CLIENT_KEY", ""), os.environ.get("TIKTOK_CLIENT_SECRET", "")
    redirect = os.environ.get("TIKTOK_REDIRECT_URI", "").strip()
    given = os.environ.get("REDIRECTED_ADDRESS", "").strip()
    summary = os.environ.get("GITHUB_STEP_SUMMARY")

    def say(text: str) -> None:
        print(text)
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(text + "\n\n")

    if not (key and secret and redirect):
        say("ERROR: add the secrets TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET and TIKTOK_REDIRECT_URI first.")
        return 1
    if not given:
        say("**Step 1.** Open this link, log in to TikTok and press Authorize:")
        say(authorize_url(key, redirect))
        say("**Step 2.** Copy the WHOLE address in the browser bar after it (it contains `code=`), then run "
            "this workflow again and paste it into *redirected_address* within 5 minutes.")
        return 0
    try:
        tok = exchange_code(key, secret, code_from_redirect(given), redirect)
        gh, repo = os.environ.get("GH_SECRETS_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
        if not (gh and repo):
            raise TikTokError("GH_SECRETS_TOKEN secret is missing, so the TikTok login cannot be saved")
        save_github_secret("TIKTOK_REFRESH_TOKEN", tok["refresh_token"], gh, repo)
        scopes = tok.get("scope", "")
        say(f"OK: TikTok connected (allowed: {scopes}). The login was saved as TIKTOK_REFRESH_TOKEN.")
        if "video.upload" not in scopes and "video.publish" not in scopes:
            say("WARNING: video posting was not allowed. Add Content Posting API to the TikTok app and connect again.")
        return 0
    except TikTokError as e:
        say(f"ERROR: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(connect_cli())
