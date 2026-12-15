"""One-time helper: turns the short token from Graph API Explorer into a Page token that does not expire.

Usage (Windows PowerShell or any terminal):
    python get_page_token.py
It asks for your App ID, App Secret and the token you copied from Graph API Explorer,
then prints FB_PAGE_ID and FB_PAGE_TOKEN for each Page you manage.
"""
from __future__ import annotations

import getpass
import sys

import requests

GRAPH = "https://graph.facebook.com/v24.0"


def exchange(app_id: str, app_secret: str, short_token: str, http=requests) -> str:
    r = http.get(f"{GRAPH}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id,
        "client_secret": app_secret, "fb_exchange_token": short_token}, timeout=30)
    data = r.json()
    if "access_token" not in data:
        raise SystemExit(f"Could not exchange the token: {data.get('error', data)}")
    return data["access_token"]


def pages(long_user_token: str, http=requests) -> list[dict]:
    r = http.get(f"{GRAPH}/me/accounts", params={
        "fields": "id,name,access_token,tasks", "access_token": long_user_token}, timeout=30)
    data = r.json()
    if "data" not in data:
        raise SystemExit(f"Could not list your Pages: {data.get('error', data)}")
    return data["data"]


def main() -> int:
    app_id = input("App ID: ").strip()
    app_secret = getpass.getpass("App Secret (hidden): ").strip()
    short = getpass.getpass("Token from Graph API Explorer (hidden): ").strip()
    long_token = exchange(app_id, app_secret, short)
    found = pages(long_token)
    if not found:
        print("No Pages found. In Graph API Explorer, tick your Page when Facebook asks which Pages to allow.")
        return 1
    for p in found:
        print("\n==========", p["name"], "==========")
        print("FB_PAGE_ID    =", p["id"])
        print("FB_PAGE_TOKEN =", p["access_token"])
        if "CREATE_CONTENT" not in p.get("tasks", []):
            print("  (warning: your role on this Page cannot create posts)")
    print("\nCopy these two values into GitHub > Settings > Secrets and variables > Actions.")
    print("Keep the token secret: anyone with it can post on your Page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
