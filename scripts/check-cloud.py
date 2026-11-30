#!/usr/bin/env python3
"""Isolated loopback compatibility check; no real cloud credentials or paid requests."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from backend.app import create_app
from backend.auth import AuthStore
from backend.providers import CloudConfig, CloudRegistry
from backend.settings import Settings


def make_handler(calls: list[dict]):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return None

        def reply(self, body: bytes, content_type: str = "application/json"):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            assert self.path == "/v1/models"
            calls.append({"method": "GET", "authorization_present": bool(self.headers.get("Authorization"))})
            self.reply(b'{"data":[{"id":"loopback-test-model"}]}')

        def do_POST(self):
            assert self.path == "/v1/chat/completions"
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append({"method": "POST", "model": body["model"], "authorization_present": bool(self.headers.get("Authorization"))})
            chunk = {"choices": [{"delta": {"content": "模拟云端连接成功。"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 8}}
            self.reply(("data: " + json.dumps(chunk, ensure_ascii=False) + "\n\ndata: [DONE]\n\n").encode(), "text/event-stream")

    return Handler


def run_isolated_check(server_port: int, calls: list[dict], report: dict) -> None:
    with tempfile.TemporaryDirectory(prefix="personal-qwen-cloud-") as directory:
        data = Path(directory)
        registry = CloudRegistry(data)
        registry.save(CloudConfig(base_url=f"http://127.0.0.1:{server_port}/v1", model_id="loopback-test-model", name="模拟云端"))
        registry.set_key("dummy-loopback-key")
        settings = Settings(data, "http://127.0.0.1:8080", "qwen3.5-9b")
        AuthStore(data / "auth.sqlite3").create_user("admin", "isolated-check-password-only", role="admin", must_change=False)
        with TestClient(create_app(settings)) as client:
            assert client.post("/api/auth/login", json={"username": "admin", "password": "isolated-check-password-only"}).status_code == 200
            assert "dummy-loopback-key" not in client.get("/api/cloud").text
            checked = client.post("/api/cloud/test").json()
            assert checked["connection"]["ok"], checked["connection"]
            cloud_id = client.post("/api/conversations", json={"provider": "cloud"}).json()["id"]
            response = client.post(f"/api/conversations/{cloud_id}/messages", json={"content": "模拟云端测试", "max_tokens": 64})
            assert "event: done" in response.text, response.text
            cloud_message = client.get(f"/api/conversations/{cloud_id}").json()["messages"][-1]
            assert cloud_message["metrics"]["provider"] == "cloud"
            local_id = client.post("/api/conversations").json()["id"]
            response = client.post(f"/api/conversations/{local_id}/messages", json={"content": "只回答：连接成功。", "max_tokens": 64})
            assert "event: done" in response.text
            local_message = client.get(f"/api/conversations/{local_id}").json()["messages"][-1]
            assert local_message["metrics"]["provider"] == "local"
            assert all(item["authorization_present"] for item in calls)
            report.update(
                passed=True,
                cloud_metrics=cloud_message["metrics"],
                local_metrics=local_message["metrics"],
                credential_returned_to_browser=False,
                cloud_http_requests=calls,
            )


def main() -> None:
    calls: list[dict] = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(calls))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "mode": "isolated loopback simulation",
        "external_provider_tested": False,
    }
    try:
        run_isolated_check(server.server_port, calls, report)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        (ROOT / "reports/cloud-integration.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
