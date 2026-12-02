import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
import threading

from backend.tests.helpers import AdminClient as TestClient
import httpx
import pytest
from pydantic import ValidationError

from backend.app import create_app
from backend.providers import CloudConfig, CloudRegistry
from backend.settings import Settings
from backend.store import Store

KEY = "dummy-test-credential-never-a-real-key"


def config(**overrides):
    return CloudConfig(**{**dict(base_url="https://cloud.example/v1", model_id="test-cloud", name="Test Cloud"), **overrides})


def setup(tmp_path, handler, local_handler=None, **overrides):
    registry = CloudRegistry(tmp_path)
    registry.save(config(**overrides))
    registry.set_key(KEY)
    def local(request):
        if local_handler:
            return local_handler(request)
        raise AssertionError("Cloud requests must not fall back to local")
    app = create_app(Settings(tmp_path, "http://local", "test-local"),
                     transport=httpx.MockTransport(local), cloud_transport=httpx.MockTransport(handler))
    return registry, TestClient(app)


def completed(text="云端回答", done=True):
    chunk = {"choices": [{"delta": {"content": text}, "finish_reason": "stop"}], "usage": {"completion_tokens": 4, "prompt_tokens": 12}}
    # An SSE data field does not require a space after the colon.
    return httpx.Response(200, text="data:" + json.dumps(chunk, ensure_ascii=False) + "\n\n" + ("data: [DONE]\n\n" if done else ""))


def create(client):
    response = client.post("/api/conversations", json={"provider": "cloud"})
    assert response.status_code == 201
    return response.json()["id"]


def test_cloud_auth_stream_persistence_and_secret_redaction(tmp_path):
    calls = []
    def handler(request):
        calls.append(request)
        assert request.headers["authorization"] == "Bearer " + KEY
        if request.method == "GET":
            return httpx.Response(200, json={"data": [{"id": "test-cloud"}]})
        payload = json.loads(request.content)
        assert payload["model"] == "test-cloud" and "max_tokens" not in payload
        assert "Q4_K_M" not in payload["messages"][0]["content"]
        return completed()
    registry, client = setup(tmp_path, handler)
    with client:
        settings = client.get("/api/cloud")
        assert settings.json()["key_set"] and KEY not in settings.text and not calls
        assert client.post("/api/cloud/test").json()["connection"]["ok"]
        assert client.get("/api/status?provider=cloud").json()["online"]
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "你好"})
        assert "event: done" in response.text and KEY not in response.text
        saved = client.get(f"/api/conversations/{cid}").json()
        assert saved["provider"] == "cloud"
        assert saved["messages"][-1]["content"] == "云端回答"
        assert saved["messages"][-1]["metrics"]["model_id"] == "test-cloud"
        assert saved["messages"][-1]["metrics"]["provider"] == "cloud"
    assert registry.key_path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("status", [401, 429, 503, 302])
def test_cloud_error_never_leaks_raw_body_or_falls_back(tmp_path, status):
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(status, text="private upstream error: " + KEY, headers={"Location": "https://other.example"})
    _, client = setup(tmp_path, handler)
    with client:
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "问题"})
        assert "event: error" in response.text and KEY not in response.text
        assert len(calls) == 1
        assert client.get(f"/api/conversations/{cid}").json()["messages"][-1]["status"] == "error"


def test_endpoint_credentials_and_existing_conversation_are_bound(tmp_path):
    registry, client = setup(tmp_path, lambda request: completed())
    with client:
        cid = create(client)
        changed = config(model_id="another-model")
        assert client.put("/api/cloud", json=changed.model_dump()).status_code == 200
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "不要发送历史"}).status_code == 409
        response = client.put("/api/cloud", json=config(base_url="https://different.example/v1").model_dump())
        assert response.json()["key_set"] is False
        assert client.post("/api/conversations", json={"provider": "cloud"}).status_code == 422
    assert registry.key(config()) == KEY
    assert registry.key(config(base_url="https://different.example/v1")) is None


def test_cloud_can_disable_optional_usage_and_accept_terminal_eof(tmp_path):
    def handler(request):
        assert "stream_options" not in json.loads(request.content)
        assert json.loads(request.content)["thinking"] == {"type": "disabled"}
        return completed(done=False)
    _, client = setup(tmp_path, handler, include_usage=False, thinking_mode="disabled")
    with client:
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "问题"})
        assert "event: done" in response.text
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "图片", "image": "data:image/png;base64,eA=="}).status_code == 422


def test_cloud_stop_closes_upstream_and_preserves_partial_answer(tmp_path):
    started = threading.Event()
    closed = threading.Event()
    class Slow(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'data: {"choices":[{"delta":{"content":"partial"}}]}\n\n'
            started.set()
            await asyncio.sleep(30)
        async def aclose(self):
            closed.set()
    _, client = setup(tmp_path, lambda request: httpx.Response(200, stream=Slow()))
    with client:
        cid = create(client)
        with ThreadPoolExecutor() as executor:
            pending = executor.submit(client.post, f"/api/conversations/{cid}/messages", json={"content": "问题"})
            assert started.wait(5)
            assert client.post(f"/api/conversations/{cid}/stop").status_code == 200
            assert "event: done" in pending.result(5).text
        message = client.get(f"/api/conversations/{cid}").json()["messages"][-1]
        assert closed.is_set() and message["status"] == "stopped" and message["content"] == "partial"


def test_legacy_database_migration_preserves_local_conversation(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as db:
        db.executescript("CREATE TABLE conversations(id TEXT PRIMARY KEY,title TEXT,created_at TEXT,updated_at TEXT); INSERT INTO conversations VALUES('legacy','已有标题','a','b');")
    store = Store(path)
    assert store.get("legacy")["provider"] == "local"
    assert store.get("legacy")["title"] == "已有标题"
    assert store.create()["provider"] == "local"


@pytest.mark.parametrize("url", ["http://external.example/v1", "https://user:password@cloud.example/v1", "https://cloud.example/v1?key=secret"])
def test_invalid_cloud_urls_are_rejected(url):
    with pytest.raises(ValidationError):
        config(base_url=url)


def test_cloud_optional_output_limit_passthrough_and_validation(tmp_path):
    payloads = []
    def handler(request):
        payloads.append(json.loads(request.content))
        return completed()
    _, client = setup(tmp_path, handler, context_size=131072, default_output_tokens=None, max_output_tokens=None)
    with client:
        cid = create(client)
        assert "event: done" in client.post(f"/api/conversations/{cid}/messages", json={"content": "无上限"}).text
        assert "max_tokens" not in payloads[-1]
        assert "event: done" in client.post(f"/api/conversations/{cid}/messages", json={"content": "手选上限", "max_tokens": 32768}).text
        assert payloads[-1]["max_tokens"] == 32768
        assert client.put("/api/cloud", json=config(context_size=131072, default_output_tokens=None, max_output_tokens=8192).model_dump()).status_code == 200
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "超限", "max_tokens": 16384}).status_code == 422
    with pytest.raises(ValidationError):
        config(context_size=32768, default_output_tokens=32768)
    with pytest.raises(ValidationError):
        config(context_size=32768, default_output_tokens=8192, max_output_tokens=4096)
