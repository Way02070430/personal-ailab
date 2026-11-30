#!/usr/bin/env python3
"""Private ECS end-to-end smoke check; local GPU generation, no paid cloud chat."""
import base64
from datetime import datetime, timezone
import getpass
import io
import json
from pathlib import Path
import time

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8012"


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
    return {"status": expected, "content": saved["content"], "metrics": saved["metrics"], "observed_first_token_ms": first_ms, "persisted_matches": True}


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
    report["vision"] = generate(client, cid, {"content": "这张图的主色是什么？只用两个字回答。", "image": "data:image/png;base64," + base64.b64encode(picture.getvalue()).decode(), "max_tokens": 32})
    assert "红" in report["vision"]["content"] or "red" in report["vision"]["content"].lower()
    image_url = client.get(f"/api/conversations/{cid}").json()["messages"][0]["image_url"]
    image_reply = client.get(image_url)
    assert image_reply.status_code == 200 and image_reply.headers["content-type"] == "image/png"
    report["image_roundtrip"] = True
    cid = new_conversation(client, created)
    report["stop"] = generate(client, cid, {"content": "从1到10000逐行连续列出所有整数，每行说明它的平方。不要省略。", "max_tokens": 1024}, stop=True)
    report["passed"] = True


def main() -> None:
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "base_url": BASE, "paid_cloud_generations": 0}
    created: list[str] = []
    password = getpass.getpass("ECS platform admin password (hidden): ")
    with httpx.Client(base_url=BASE, trust_env=False, timeout=httpx.Timeout(120, connect=10)) as client:
        report["anonymous_data_status"] = client.get("/api/conversations").status_code
        assert report["anonymous_data_status"] == 401
        login = client.post("/api/auth/login", json={"username": "admin", "password": password}, headers={"Origin": BASE, "Sec-Fetch-Site": "same-origin"})
        login.raise_for_status()
        del password
        assert not login.json()["user"]["must_change_password"]
        report["cookie_names"] = list(client.cookies.keys())
        assert "qwen_ecs_session" in report["cookie_names"]
        before = client.get("/api/conversations").json()
        report["existing_conversations"] = len(before)
        try:
            run_smoke_cases(client, created, report)
        finally:
            cleanup = []
            for cid in created:
                client.post(f"/api/conversations/{cid}/stop")
                cleanup.append(client.delete(f"/api/conversations/{cid}").status_code)
            report["test_conversation_cleanup"] = cleanup
            report["original_conversations_retained"] = {item["id"] for item in before}.issubset({item["id"] for item in client.get("/api/conversations").json()})
            client.post("/api/auth/logout")
            (ROOT / "reports/ecs-platform-smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
