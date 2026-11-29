"""Interactive authenticated client for live verification scripts."""
import getpass
from http.cookiejar import CookieJar
import json
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler, Request


def authenticated_opener(base):
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    username = input("Platform username [admin]: ").strip() or "admin"
    password = getpass.getpass("Platform password (hidden): ")
    body = json.dumps({"username": username, "password": password}).encode()
    with client.open(Request(base + "/api/auth/login", data=body, headers={"Content-Type": "application/json"}), timeout=30) as response:
        user = json.load(response)["user"]
    if user["must_change_password"]:
        raise SystemExit("Change your initial password in the platform before running live checks.")
    return client
