#!/usr/bin/env python3
"""Isolated, loopback-only UI verification with disposable accounts and model mocks.

Never use this preview process or its published test credentials for deployment.
"""
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx
import uvicorn
from backend.app import create_app
from backend.auth import AuthStore
from backend.providers import CloudConfig, CloudRegistry
from backend.settings import Settings


def mock(request):
    if request.url.path == "/health":
        return httpx.Response(200, json={"status": "ok"})
    if request.url.path.endswith("/models"):
        return httpx.Response(200, json={"data": [{"id": "preview-model"}]})
    if request.url.path == "/props":
        return httpx.Response(200, json={"modalities": {"vision": True}, "default_generation_settings": {"n_ctx": 32768}})
    content = {
        "choices": [{"delta": {"content": "这是隔离测试的模拟回答。公式：$E=mc^2$。"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 10},
    }
    return httpx.Response(200, text="data: " + json.dumps(content, ensure_ascii=False) + "\n\ndata: [DONE]\n\n")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="qwen-accounts-preview-") as directory:
        data = Path(directory)
        auth = AuthStore(data / "auth.sqlite3")
        for username, role in (("admin", "admin"), ("student", "member"), ("visitor", "member")):
            auth.create_user(username, "preview-only-password-123", role=role, must_change=username == "student")
        registry = CloudRegistry(data)
        registry.save(CloudConfig(base_url="https://mock.example/v1", model_id="preview-model", name="模拟云端"))
        registry.set_key("dummy-ui-test-key")
        app = create_app(Settings(data, "http://mock", "preview-model"), httpx.MockTransport(mock), httpx.MockTransport(mock))
        uvicorn.run(app, host="127.0.0.1", port=8011)


if __name__ == "__main__":
    main()
