import base64
import datetime as dt
import json
from pathlib import Path

import pytest

from autoposter import main, tiktok, writer
from autoposter.config import PageConfig


class R:
    def __init__(self, status=200, payload=None):
        self.status_code, self._p = status, payload or {}
        self.text = json.dumps(self._p)

    def json(self):
        return self._p


class Http:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def _go(self, method, url, **kw):
        self.calls.append((method, url, kw))
        return self.responses.pop(0)

    def post(self, url, **kw):
        return self._go("POST", url, **kw)

    def get(self, url, **kw):
        return self._go("GET", url, **kw)

    def put(self, url, **kw):
        return self._go("PUT", url, **kw)


OK = {"error": {"code": "ok"}}


def test_authorize_url_and_code():
    u = tiktok.authorize_url("KEY", "https://github.com/me/repo")
    assert u.startswith("https://www.tiktok.com/v2/auth/authorize/?") and "video.upload" in u and "KEY" in u
    assert tiktok.code_from_redirect("https://github.com/me/repo?code=abc%2A1&scopes=x&state=autoposter") == "abc*1"
    assert tiktok.code_from_redirect("  rawcode ") == "rawcode"
    with pytest.raises(tiktok.TikTokError, match="denied"):
        tiktok.code_from_redirect("https://x.y/?error=access_denied&error_description=denied")


def video(tmp_path):
    v = tmp_path / "reel.mp4"
    v.write_bytes(b"v" * 5000)
    return v


def test_inbox_upload_flow(tmp_path):
    http = Http([R(200, {"data": {"publish_id": "P1", "upload_url": "https://up.tiktok/x?y=1"}, **OK}),
                 R(201),
                 R(200, {"data": {"status": "PROCESSING_UPLOAD"}, **OK}),
                 R(200, {"data": {"status": "SEND_TO_USER_INBOX"}, **OK})])
    pid = tiktok.TikTok("AT", http).post_video(video(tmp_path), "cap", "inbox", sleep=lambda s: None)
    assert pid == "P1"
    init, put = http.calls[0], http.calls[1]
    assert init[1].endswith("/v2/post/publish/inbox/video/init/")
    assert init[2]["json"]["source_info"] == {"source": "FILE_UPLOAD", "video_size": 5000, "chunk_size": 5000,
                                              "total_chunk_count": 1}
    assert init[2]["headers"]["Authorization"] == "Bearer AT"
    assert put[2]["headers"]["Content-Range"] == "bytes 0-4999/5000" and put[1] == "https://up.tiktok/x?y=1"


def test_direct_post_needs_public_option(tmp_path):
    http = Http([R(200, {"data": {"privacy_level_options": ["SELF_ONLY"]}, **OK})])
    with pytest.raises(tiktok.TikTokError, match="use tiktok: inbox"):
        tiktok.TikTok("AT", http).post_video(video(tmp_path), "cap", "direct")
    http = Http([R(200, {"data": {"privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"]}, **OK}),
                 R(200, {"data": {"publish_id": "P2", "upload_url": "https://up"}, **OK}), R(200),
                 R(200, {"data": {"status": "PUBLISH_COMPLETE"}, **OK})])
    assert tiktok.TikTok("AT", http).post_video(video(tmp_path), "c" * 3000, "direct", sleep=lambda s: None) == "P2"
    info = http.calls[1][2]["json"]["post_info"]
    assert info["privacy_level"] == "PUBLIC_TO_EVERYONE" and info["is_aigc"] is True and len(info["title"]) == 2200


def test_unaudited_error_is_explained(tmp_path):
    http = Http([R(200, {"data": {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}, **OK}),
                 R(403, {"error": {"code": "unaudited_client_can_only_post_to_private_accounts", "message": "x"}})])
    with pytest.raises(tiktok.TikTokError, match="not approved"):
        tiktok.TikTok("AT", http).post_video(video(tmp_path), "c", "direct")


def test_refresh_saves_rotated_token(tmp_path, monkeypatch):
    from nacl import public
    sk = public.PrivateKey.generate()
    pk = base64.b64encode(bytes(sk.public_key)).decode()
    for k, v in {"TIKTOK_CLIENT_KEY": "K", "TIKTOK_CLIENT_SECRET": "S", "TIKTOK_REFRESH_TOKEN": "old",
                 "GH_SECRETS_TOKEN": "gh", "GITHUB_REPOSITORY": "me/repo"}.items():
        monkeypatch.setenv(k, v)
    http = Http([R(200, {"access_token": "AT", "refresh_token": "new", "open_id": "o"}),
                 R(200, {"key": pk, "key_id": "kid"}), R(204),
                 R(200, {"data": {"publish_id": "P", "upload_url": "https://up"}, **OK}), R(200),
                 R(200, {"data": {"status": "SEND_TO_USER_INBOX"}, **OK})])
    assert tiktok.post_from_env(video(tmp_path), "cap", "inbox", log=lambda *_: None, http=http) == "P"
    assert http.calls[0][2]["data"]["grant_type"] == "refresh_token"
    put = http.calls[2]
    assert put[1] == "https://api.github.com/repos/me/repo/actions/secrets/TIKTOK_REFRESH_TOKEN"
    enc = base64.b64decode(put[2]["json"]["encrypted_value"])
    assert public.SealedBox(sk).decrypt(enc) == b"new"


def test_bad_refresh_token(monkeypatch, tmp_path):
    for k, v in {"TIKTOK_CLIENT_KEY": "K", "TIKTOK_CLIENT_SECRET": "S", "TIKTOK_REFRESH_TOKEN": "old"}.items():
        monkeypatch.setenv(k, v)
    http = Http([R(400, {"error": "invalid_grant", "error_description": "Refresh token is invalid"})])
    with pytest.raises(tiktok.TikTokError, match="Connect TikTok again"):
        tiktok.post_from_env(video(tmp_path), "c", "inbox", http=http)


def test_connect_cli_prints_link(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "K")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "S")
    monkeypatch.setenv("TIKTOK_REDIRECT_URI", "https://github.com/me/repo")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "sum.md"))
    monkeypatch.delenv("REDIRECTED_ADDRESS", raising=False)
    assert tiktok.connect_cli() == 0
    assert "tiktok.com/v2/auth/authorize" in (tmp_path / "sum.md").read_text()


def test_main_posts_reel_to_facebook_and_tiktok(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "HISTORY", tmp_path / "history.json")
    monkeypatch.setattr(main, "OUTPUT", tmp_path / "output")
    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(main, "load_page_config",
                        lambda: PageConfig(page_name="P", topic="t", formats=["reel"], tiktok="inbox"))
    monkeypatch.setattr(main, "write_post", lambda *a, **k: {"title": "T", "caption": "C", "hashtags": ["#a"]})

    def fake_reel(post, workdir, **kw):
        out = workdir / "reel.mp4"
        out.write_bytes(b"x")
        return out

    monkeypatch.setattr(main, "make_reel", fake_reel)
    for k in ("GEMINI_API_KEY", "FB_PAGE_ID", "FB_PAGE_TOKEN"):
        monkeypatch.setenv(k, "1")

    class Page:
        def __init__(self, *a): pass
        def whoami(self): return {"id": "1", "name": "P"}
        def post_reel(self, media, cap): raise main.FacebookError("fb down")

    sent = {}
    monkeypatch.setattr(main, "FacebookPage", Page)
    monkeypatch.setattr(main.tiktok, "post_from_env", lambda v, c, m, ai, log: sent.update(m=m, c=c) or "TT1")
    with pytest.raises(main.FacebookError):       # Facebook failed: the run is marked failed...
        main.run(today=dt.date(2026, 12, 19), log=lambda *_: None)
    assert sent == {"m": "inbox", "c": "C\n\n#a"}  # ...but TikTok still got the reel
    hist = json.loads((tmp_path / "history.json").read_text())
    assert hist[-1]["tiktok_id"] == "TT1" and hist[-1]["post_id"] is None
