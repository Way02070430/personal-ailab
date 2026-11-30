#!/usr/bin/env python3
"""Generate a real long answer through the platform and verify persisted token count."""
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
LONG_PROMPT = (
    "请编写一本完整的 Python 编程练习手册，严格编号从 1 连续到 600。"
    "每个练习都必须包含：不同的题目、一段可运行的 Python 代码、至少三句话的详细解释。"
    "覆盖数据结构、字符串、文件处理、并发、测试、网络和算法。"
    "直接从第1题开始持续写出所有600题，不要目录、不要总结、不要省略或用占位符，不要询问是否继续。"
)


def request_json(client, path: str, method: str = "GET", data=None):
    raw = json.dumps(data).encode() if data is not None else None
    with client.open(
        Request(BASE + path, method=method, data=raw, headers={"Content-Type": "application/json"}),
        timeout=300,
    ) as response:
        body = response.read()
        return json.loads(body) if body else None


def stream_long_response(client, cid: str, started: float, report: dict) -> dict:
    last_progress = started
    characters = 0
    message = {}
    payload = {"content": LONG_PROMPT, "max_tokens": 12288}
    with client.open(
        Request(BASE + f"/api/conversations/{cid}/messages", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}),
        timeout=300,
    ) as response:
        name = None
        for line in response:
            value = line.decode().strip()
            if value.startswith("event: "):
                name = value[7:]
            elif value.startswith("data: "):
                data = json.loads(value[6:])
                if name == "token":
                    characters += len(data["delta"])
                    if time.perf_counter() - last_progress >= 30:
                        print(json.dumps({"elapsed_s": round(time.perf_counter() - started), "characters_received": characters}), flush=True)
                        last_progress = time.perf_counter()
                elif name in {"done", "error"}:
                    message = data["message"]
                    report.update(status=message["status"], metrics=message["metrics"], error=data.get("detail"))
                    (ROOT / "reports/platform-long-output.md").write_text(message["content"], encoding="utf-8")
    return message


def main() -> None:
    client = authenticated_opener(BASE)
    cid = request_json(client, "/api/conversations", "POST")["id"]
    started = time.perf_counter()
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "requested_output_tokens": 12288}
    try:
        message = stream_long_response(client, cid, started, report)
        saved = request_json(client, f"/api/conversations/{cid}")["messages"][-1]
        report["persisted_matches"] = saved["content"] == message.get("content")
        report["elapsed_seconds"] = time.perf_counter() - started
        report["passed"] = (
            saved["status"] == "completed"
            and (saved["metrics"].get("output_tokens") or 0) > 10000
            and report["persisted_matches"]
        )
    finally:
        request_json(client, f"/api/conversations/{cid}/stop", "POST")
        request_json(client, f"/api/conversations/{cid}", "DELETE")
        (ROOT / "reports/platform-long-output.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    if not report.get("passed"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
