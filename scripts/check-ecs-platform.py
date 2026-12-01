#!/usr/bin/env python3
"""ECS end-to-end smoke check (private tunnel or public HTTPS); local GPU generation, no paid cloud chat."""
import argparse
import base64
from datetime import datetime, timezone
import getpass
import io
import json
from pathlib import Path
import re
import socket
import sys
import time
from urllib.parse import urlsplit

import httpcore
from httpcore._backends.sync import SyncStream
import httpx
from PIL import Image

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ssh_tcp_clamp import open_clamped_socket

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8012"
MIIT_URL = "https://beian.miit.gov.cn/"


class _ClampedBackend(httpcore.SyncBackend):
    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        try:
            sock = open_clamped_socket(host, port, timeout=timeout or 10.0)
        except TimeoutError as exc:
            raise httpcore.ConnectTimeout(str(exc)) from exc
        except OSError as exc:
            raise httpcore.ConnectError(str(exc)) from exc
        if timeout is not None:
            sock.settimeout(timeout)
        return SyncStream(sock)


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=BASE, help="Target platform base URL")
    parser.add_argument("--www-host", default="", help="Optional www hostname to verify 301/308 redirect")
    parser.add_argument("--expect-icp", default="", help="Optional ICP filing string expected in frontend bundle")
    parser.add_argument(
        "--output",
        default=str(ROOT / "reports/ecs-platform-smoke.json"),
        help="JSON report output path",
    )
    args = parser.parse_args(argv)
    args.base_url = args.base_url.rstrip("/")
    if urlsplit(args.base_url).scheme not in {"http", "https"}:
        parser.error("--base-url must start with http:// or https://")
    return args


def events(response):
    response.raise_for_status()
    name = None
    for line in response.iter_lines():
        if line.startswith("event: "):
            name = line[7:]
        elif line.startswith("data: "):
            yield name, json.loads(line[6:])


def new_conversation(client, created: list[str]) -> str:
    response = client.post("/api/conversations", json={"provider": "local"})
    response.raise_for_status()
    cid = response.json()["id"]
    created.append(cid)
    return cid


def generate(client, cid: str, payload: dict, stop: bool = False) -> dict:
    started = time.perf_counter()
    first_ms = None
    terminal = None
    stop_sent = False
    with client.stream("POST", f"/api/conversations/{cid}/messages", json=payload) as response:
        for name, item in events(response):
            if name == "token" and first_ms is None:
                first_ms = (time.perf_counter() - started) * 1000
            if stop and name == "token" and not stop_sent:
                stopped = client.post(f"/api/conversations/{cid}/stop")
                stopped.raise_for_status()
                stop_sent = True
            if name in {"done", "error"}:
                terminal = item
    assert terminal and terminal["message"]["content"], "No terminal content received"
    assert not terminal.get("detail"), terminal.get("detail")
    expected = "stopped" if stop else "completed"
    assert terminal["message"]["status"] == expected
    saved = client.get(f"/api/conversations/{cid}").json()["messages"][-1]
    assert saved["content"] == terminal["message"]["content"] and saved["status"] == expected
    return {
        "status": expected,
        "content": saved["content"],
        "metrics": saved["metrics"],
        "observed_first_token_ms": first_ms,
        "persisted_matches": True,
    }


def _default_transport() -> httpx.HTTPTransport:
    transport = httpx.HTTPTransport(trust_env=False)
    if hasattr(socket, "TCP_MAXSEG") and hasattr(transport, "_pool"):
        transport._pool._network_backend = _ClampedBackend()
    return transport


def check_www_redirect(
    www_host: str,
    target_base: str,
    transport: httpx.BaseTransport | None = None,
) -> dict:
    expected_target = f"{target_base}/"
    result: dict = {}
    client_transport = transport or _default_transport()
    with httpx.Client(follow_redirects=False, trust_env=False, transport=client_transport, timeout=15) as probe:
        if target_base.startswith("https://"):
            http_url = target_base.replace("https://", "http://", 1) + "/"
            http_res = probe.get(http_url)
            assert http_res.status_code in {301, 308}, f"Expected HTTP->HTTPS redirect, got {http_res.status_code}"
            assert http_res.headers.get("location", "").startswith(target_base), http_res.headers.get("location")
            result["http_to_https_status"] = http_res.status_code
        www_res = probe.get(f"https://{www_host}/")
        assert www_res.status_code in {301, 308}, f"Expected www redirect, got {www_res.status_code}"
        location = www_res.headers.get("location", "")
        assert location == expected_target, f"Expected redirect to {expected_target}, got {location}"
        result["www_https_status"] = www_res.status_code
        result["www_location"] = location
    return result


def check_icp_notice(client: httpx.Client, expected_icp: str) -> dict:
    home = client.get("/")
    home.raise_for_status()
    candidates = [("/", home.text)]
    for asset in re.findall(r'src="(/assets/[^"]+\.js)"', home.text):
        asset_res = client.get(asset)
        asset_res.raise_for_status()
        candidates.append((asset, asset_res.text))
    for source, text in candidates:
        if expected_icp in text and MIIT_URL in text:
            return {"icp_number": expected_icp, "miit_url_present": True, "verified_in": source}
    raise AssertionError(f"ICP filing {expected_icp!r} and {MIIT_URL!r} not found in frontend bundle")


def check_session_cookie(login_response: httpx.Response, client: httpx.Client, is_https: bool) -> dict:
    names = list(client.cookies.keys())
    assert "qwen_ecs_session" in names, f"Missing session cookie in {names}"
    raw_headers = [h for h in login_response.headers.get_list("set-cookie") if "qwen_ecs_session=" in h]
    assert raw_headers, "Missing Set-Cookie header for qwen_ecs_session"
    lowered = raw_headers[-1].lower()
    has_httponly = "httponly" in lowered
    has_secure = "secure" in lowered
    assert has_httponly, "qwen_ecs_session must be HttpOnly"
    if is_https:
        assert has_secure, "qwen_ecs_session must have Secure attribute over HTTPS"
    return {"cookie_names": names, "httponly": has_httponly, "secure": has_secure}


def run_smoke_cases(client: httpx.Client, created: list[str], report: dict) -> None:
    status = client.get("/api/status").json()
    assert status["online"] and status["image_input"]
    report["local_model"] = {key: status[key] for key in ("model_id", "context_size", "image_input", "max_output_tokens")}
    cloud = client.get("/api/cloud").json()
    assert cloud["key_set"] and cloud["ready"]
    report["cloud_configuration"] = {key: cloud[key] for key in ("model_id", "key_set", "ready")}
    # Read-only models lookup through the cloud backend; never calls cloud chat/completions.
    checked = client.post("/api/cloud/test")
    checked.raise_for_status()
    report["cloud_models_lookup"] = checked.json()["connection"]
    assert report["cloud_models_lookup"]["ok"], report["cloud_models_lookup"]["message"]
    cid = new_conversation(client, created)
    report["text"] = generate(client, cid, {"content": "只回答：部署连接成功。", "max_tokens": 64})
    picture = io.BytesIO()
    Image.new("RGB", (64, 64), "red").save(picture, "PNG")
    cid = new_conversation(client, created)
    encoded = "data:image/png;base64," + base64.b64encode(picture.getvalue()).decode()
    report["vision"] = generate(client, cid, {"content": "这张图的主色是什么？只用两个字回答。", "image": encoded, "max_tokens": 32})
    assert "红" in report["vision"]["content"] or "red" in report["vision"]["content"].lower()
    image_url = client.get(f"/api/conversations/{cid}").json()["messages"][0]["image_url"]
    image_reply = client.get(image_url)
    assert image_reply.status_code == 200 and image_reply.headers["content-type"] == "image/png"
    report["image_roundtrip"] = True
    cid = new_conversation(client, created)
    prompt = "从1到10000逐行连续列出所有整数，每行说明它的平方。不要省略。"
    report["stop"] = generate(client, cid, {"content": prompt, "max_tokens": 1024}, stop=True)
    report["passed"] = True


def _cleanup_and_write(
    client: httpx.Client,
    created: list[str],
    before_ids: set[str],
    report: dict,
    output_path: Path,
) -> None:
    cleanup = []
    for cid in created:
        client.post(f"/api/conversations/{cid}/stop")
        cleanup.append(client.delete(f"/api/conversations/{cid}").status_code)
    report["test_conversation_cleanup"] = cleanup
    current_ids = {item["id"] for item in client.get("/api/conversations").json()}
    report["original_conversations_retained"] = before_ids.issubset(current_ids)
    client.post("/api/auth/logout")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv=None) -> None:
    args = parse_args(argv)
    is_https = args.base_url.startswith("https://")
    out_path = Path(args.output) if Path(args.output).is_absolute() else ROOT / args.output
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "base_url": args.base_url, "paid_cloud_generations": 0}
    if args.www_host:
        report["redirects"] = check_www_redirect(args.www_host, args.base_url)
    created: list[str] = []
    password = getpass.getpass("ECS platform admin password (hidden): ")
    with httpx.Client(
        base_url=args.base_url,
        trust_env=False,
        transport=_default_transport(),
        timeout=httpx.Timeout(120, connect=10),
    ) as client:
        if args.expect_icp:
            report["icp_filing"] = check_icp_notice(client, args.expect_icp)
        report["anonymous_data_status"] = client.get("/api/conversations").status_code
        assert report["anonymous_data_status"] == 401
        headers = {"Origin": args.base_url, "Sec-Fetch-Site": "same-origin"}
        login = client.post("/api/auth/login", json={"username": "admin", "password": password}, headers=headers)
        login.raise_for_status()
        del password
        assert not login.json()["user"]["must_change_password"]
        cookie_info = check_session_cookie(login, client, is_https=is_https)
        report["cookie_names"] = cookie_info["cookie_names"]
        report["cookie_security"] = {"httponly": cookie_info["httponly"], "secure": cookie_info["secure"]}
        before = client.get("/api/conversations").json()
        report["existing_conversations"] = len(before)
        try:
            run_smoke_cases(client, created, report)
        finally:
            _cleanup_and_write(client, created, {item["id"] for item in before}, report, out_path)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
