#!/usr/bin/env python3
"""Live smoke test. Creates and removes only its own conversations."""
import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from urllib.request import Request

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from platform_session import authenticated_opener

ROOT = SCRIPT_DIR.parent
BASE = "http://127.0.0.1:8010"


def request_json(client, path: str, method: str = "GET", data=None):
    raw = json.dumps(data).encode() if data is not None else None
    with client.open(
        Request(BASE + path, data=raw, method=method, headers={"Content-Type": "application/json"}),
        timeout=120,
    ) as response:
        body = response.read()
        return json.loads(body) if body else None


def create_conversation(client, created: list[str]) -> str:
    cid = request_json(client, "/api/conversations", "POST")["id"]
    created.append(cid)
    return cid


def generate(client, cid: str, data: dict, stop: bool = False) -> dict:
    started = time.perf_counter()
    first_token = None
    events = []
    raw = json.dumps(data).encode()
    with client.open(
        Request(BASE + f"/api/conversations/{cid}/messages", data=raw, headers={"Content-Type": "application/json"}),
        timeout=120,
    ) as response:
        name = None
        for line in response:
            text = line.decode().strip()
            if text.startswith("event: "):
                name = text[7:]
            elif text.startswith("data: "):
                item = json.loads(text[6:])
                events.append((name, item))
                if name == "token" and first_token is None:
                    first_token = (time.perf_counter() - started) * 1000
                    if stop:
                        request_json(client, f"/api/conversations/{cid}/stop", "POST")
    assert events[-1][0] == "done", events[-1]
    return {"message": events[-1][1]["message"], "observed_first_token_ms": first_token}


def run_platform_cases(client, created: list[str], report: dict) -> None:
    assert request_json(client, "/api/status")["online"]
    capability_cid = create_conversation(client, created)
    capability = generate(client, capability_cid, {"content": "你可以识图吗？请说明当前支持的输入和上下文长度，用三句话回答。", "max_tokens": 256})
    assert capability["message"]["status"] == "completed"
    report["capability_description"] = capability
    grounded = generate(client, capability_cid, {"content": "你能看懂我上传的图片吗？", "max_tokens": 256})
    assert grounded["message"]["metrics"]["response_source"] == "runtime"
    assert "已确认启用视觉能力" in grounded["message"]["content"]
    report["grounded_vision_capability"] = grounded
    cid = create_conversation(client, created)
    text = generate(client, cid, {"content": "只回答：连接成功。", "max_tokens": 64})
    assert text["message"]["status"] == "completed" and text["message"]["content"].strip()
    assert request_json(client, f"/api/conversations/{cid}")["messages"][-1]["content"] == text["message"]["content"]
    report["text"] = text
    stopped = generate(client, cid, {"content": "请详细讲解 C++ 内存管理，分二十个小节，每节给一个代码例子。", "max_tokens": 2048}, stop=True)
    assert stopped["message"]["status"] == "stopped" and stopped["message"]["content"]
    assert request_json(client, f"/api/conversations/{cid}")["messages"][-1]["status"] == "stopped"
    report["stopped"] = stopped
    image_cid = create_conversation(client, created)
    image = "data:image/png;base64," + base64.b64encode((ROOT / "reports/vision-smoke-input.png").read_bytes()).decode()
    vision = generate(client, image_cid, {"content": "请简短说明图中两个形状的颜色和左右位置。", "image": image, "max_tokens": 128})
    assert vision["message"]["status"] == "completed"
    assert "红" in vision["message"]["content"] and "蓝" in vision["message"]["content"]
    report["vision"] = vision
    assert request_json(client, "/api/status")["active_requests"] == 0
    report["passed"] = True


def main() -> None:
    client = authenticated_opener(BASE)
    created: list[str] = []
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "base_url": BASE}
    try:
        run_platform_cases(client, created, report)
    finally:
        for cid in created:
            request_json(client, f"/api/conversations/{cid}/stop", "POST")
            request_json(client, f"/api/conversations/{cid}", "DELETE")
        (ROOT / "reports/platform-smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "text_metrics": report["text"]["message"]["metrics"],
                "capability_answer": report["capability_description"]["message"]["content"],
                "stop_status": report["stopped"]["message"]["status"],
                "vision_answer": report["vision"]["message"]["content"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
