import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
import threading

import anyio
from backend.tests.helpers import AdminClient as TestClient
import httpx
from PIL import Image
import pytest

from backend.app import create_app
from backend.settings import Settings
from backend.store import ConversationBusy, Store


def stream(text="测试回答", done=True, finish_reason="stop"):
    body = "data: " + json.dumps({"choices": [{"delta": {"content": text}}]}, ensure_ascii=False) + "\n\n"
    if done:
        body += "data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": finish_reason}], "usage": {"completion_tokens": 4}}) + "\n\ndata: [DONE]\n\n"
    return httpx.Response(200, text=body)


def client_for(tmp_path, handler):
    def routed(request):
        if request.url.path == "/props":
            return httpx.Response(200, json={"modalities": {"vision": True}, "default_generation_settings": {"n_ctx": 32768}})
        return handler(request)
    return TestClient(create_app(Settings(tmp_path, "http://model", "qwen3.5-9b"), httpx.MockTransport(routed)))


def create(client):
    return client.post("/api/conversations").json()["id"]


def test_stream_persistence_and_history(tmp_path):
    payloads = []

    def handler(request):
        payloads.append(json.loads(request.content))
        return stream()

    with client_for(tmp_path, handler) as client:
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "解释指针"})
        assert "event: token" in response.text and "event: done" in response.text
        assert "max_tokens" not in payloads[-1]
        saved = client.get(f"/api/conversations/{cid}").json()
        assert saved["messages"][-1]["content"] == "测试回答"
        assert saved["messages"][-1]["metrics"]["output_tokens"] == 4
        client.post(f"/api/conversations/{cid}/messages", json={"content": "举个例子"})
        assert [m["role"] for m in payloads[-1]["messages"]] == ["system", "user", "assistant", "user"]
        assert client.patch(f"/api/conversations/{cid}", json={"title": "指针学习"}).status_code == 204
    with client_for(tmp_path, handler) as restarted:
        assert restarted.get(f"/api/conversations/{cid}").json()["title"] == "指针学习"
        assert len(restarted.get(f"/api/conversations/{cid}").json()["messages"]) == 4


def test_output_budget_and_grounded_vision_capability(tmp_path):
    payloads = []
    def handler(request):
        payloads.append(json.loads(request.content))
        return stream("我无法识图", finish_reason="length")
    with client_for(tmp_path, handler) as client:
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "你可以识图吗"})
        assert "已确认启用视觉能力" in response.text
        assert client.get(f"/api/conversations/{cid}").json()["messages"][-1]["metrics"]["response_source"] == "runtime"
        assert payloads == []
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "请写长文", "max_tokens": 24576})
        assert "event: done" in response.text and payloads[-1]["max_tokens"] == 24576
        assert client.get(f"/api/conversations/{cid}").json()["messages"][-1]["metrics"]["finish_reason"] == "length"
        # The mocked model just denied vision; this must not poison a later capability answer.
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "你能看懂图片吗？"})
        assert "已确认启用视觉能力" in response.text and len(payloads) == 1

    capped_dir = tmp_path / "capped"
    def capped_routed(request):
        if request.url.path == "/props":
            return httpx.Response(200, json={"modalities": {"vision": True}, "default_generation_settings": {"n_ctx": 32768}})
        return handler(request)
    capped_app = create_app(Settings(capped_dir, "http://model", "qwen3.5-9b", max_output_tokens=16384), httpx.MockTransport(capped_routed))
    with TestClient(capped_app) as capped_client:
        capped_cid = create(capped_client)
        assert capped_client.post(f"/api/conversations/{capped_cid}/messages", json={"content": "问题", "max_tokens": 16385}).status_code == 422


def test_vision_capability_is_not_claimed_when_projector_is_absent(tmp_path):
    def handler(request):
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "qwen3.5-9b"}]})
        if request.url.path == "/props":
            return httpx.Response(200, json={"modalities": {"vision": False}, "default_generation_settings": {"n_ctx": 32768}})
        raise AssertionError("A capability question should not be sent to the model")
    app = create_app(Settings(tmp_path, "http://model", "qwen3.5-9b"), httpx.MockTransport(handler))
    with TestClient(app) as client:
        assert client.get("/api/status").json()["image_input"] is False
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "你可以识图吗"})
        assert "未启用视觉能力" in response.text


def test_failed_turn_is_excluded_from_next_context(tmp_path):
    payloads = []

    def handler(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(503) if len(payloads) == 1 else stream()

    with client_for(tmp_path, handler) as client:
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "失败的问题"})
        assert "event: error" in response.text
        assert client.get(f"/api/conversations/{cid}").json()["messages"][-1]["status"] == "error"
        client.post(f"/api/conversations/{cid}/messages", json={"content": "新的问题"})
        assert len(payloads[-1]["messages"]) == 2
        assert payloads[-1]["messages"][-1]["content"] == "新的问题"


def test_truncated_stream_preserves_partial_answer(tmp_path):
    with client_for(tmp_path, lambda request: stream("已收到的内容", done=False)) as client:
        cid = create(client)
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": "问题"})
        assert "event: error" in response.text
        message = client.get(f"/api/conversations/{cid}").json()["messages"][-1]
        assert message["content"] == "已收到的内容" and message["status"] == "error"


def test_stop_releases_busy_conversation_and_saves_partial(tmp_path):
    started = threading.Event()

    class SlowStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield ('data: ' + json.dumps({"choices": [{"delta": {"content": "部分回答"}}]}, ensure_ascii=False) + '\n\n').encode()
            started.set()
            await anyio.sleep(30)

    with client_for(tmp_path, lambda request: httpx.Response(200, stream=SlowStream())) as client:
        cid = create(client)
        with ThreadPoolExecutor() as executor:
            pending = executor.submit(client.post, f"/api/conversations/{cid}/messages", json={"content": "长回答"})
            assert started.wait(5)
            assert client.delete(f"/api/conversations/{cid}").status_code == 409
            assert client.post(f"/api/conversations/{cid}/messages", json={"content": "重复"}).status_code == 409
            assert client.post(f"/api/conversations/{cid}/stop").status_code == 200
            assert "event: done" in pending.result(timeout=5).text
        message = client.get(f"/api/conversations/{cid}").json()["messages"][-1]
        assert message["status"] == "stopped" and message["content"] == "部分回答"
        assert client.delete(f"/api/conversations/{cid}").status_code == 204


def test_image_roundtrip_cleanup_and_invalid_input(tmp_path):
    payloads = []

    def handler(request):
        payloads.append(json.loads(request.content))
        return stream()

    image = io.BytesIO()
    Image.new("RGB", (12, 12), "red").save(image, "PNG")
    uri = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
    with client_for(tmp_path, handler) as client:
        cid = create(client)
        assert client.post(f"/api/conversations/{cid}/messages", json={"image": "data:image/png;base64,invalid"}).status_code == 422
        assert not list((tmp_path / "images").iterdir())
        response = client.post(f"/api/conversations/{cid}/messages", json={"image": uri})
        assert "event: done" in response.text
        assert payloads[-1]["messages"][-1]["content"][1]["type"] == "image_url"
        url = client.get(f"/api/conversations/{cid}").json()["messages"][0]["image_url"]
        assert client.get(url).status_code == 200
        assert client.delete(f"/api/conversations/{cid}").status_code == 204
        assert client.get(url).status_code == 404
        assert not list((tmp_path / "images").iterdir())


def test_crash_recovery_and_transaction_guard(tmp_path):
    path = tmp_path / "test.sqlite3"
    store = Store(path)
    cid = store.create()["id"]
    _, _, assistant = store.prepare(cid, "问题")
    store.checkpoint(assistant, "检查点内容")
    with pytest.raises(ConversationBusy):
        store.prepare(cid, "重复请求")
    recovered = Store(path)
    message = recovered.get(cid)["messages"][-1]
    assert message["status"] == "stopped" and message["content"] == "检查点内容"
    recovered.prepare(cid, "恢复后继续")
