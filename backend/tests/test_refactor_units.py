import ast
import asyncio
import base64
import io
import logging
from pathlib import Path
import time
import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from PIL import Image

import backend.app as app_module
from backend.auth_middleware import AuthMiddleware
from backend.auth_store import (
    AuthStore,
    COOKIE,
    SESSION_SECONDS,
    password_hash,
    valid_password,
    verify_password,
)
from backend.generation import GenerationManager, sse_event
from backend.media import (
    build_system_prompt,
    match_vision_capability_reply,
    model_messages,
    save_image,
)
from backend.providers import CloudConfig, CloudRegistry
from backend.routes import ChatInput, CreateInput, RenameInput, create_api_router
from backend.runtime import (
    build_cloud_public,
    fetch_local_runtime,
    probe_cloud_connection,
    probe_local_status,
)
from backend.settings import Settings
from backend.store import Store
from backend.tests.helpers import TEST_PASSWORD


def test_auth_store_constants_and_password_hashing():
    assert COOKIE == "qwen_session"
    assert SESSION_SECONDS == 7 * 24 * 3600

    encoded = password_hash(TEST_PASSWORD)
    assert encoded.startswith("scrypt$32768$8$3$")
    assert verify_password(TEST_PASSWORD, encoded) is True
    assert verify_password("wrong-password-1234", encoded) is False


def test_valid_password_boundaries():
    valid_password("a" * 12)
    valid_password("b" * 128)
    for bad in ("short11char", "c" * 129):
        with pytest.raises(HTTPException) as exc:
            valid_password(bad)
        assert exc.value.status_code == 422


def test_auth_store_session_rejects_empty_and_oversized_tokens(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    user = store.create_user("alice", TEST_PASSWORD, role="member", must_change=False)
    token = store.issue(user["id"])

    assert store.session("") is None
    assert store.session("x" * 129) is None
    assert store.session(token)["username"] == "alice"

    store.revoke(token)
    assert store.session(token) is None


def test_auth_store_rate_limit_clears_user_bucket_after_success(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    store.create_user("bob", TEST_PASSWORD, role="member", must_change=False)

    for _ in range(9):
        with pytest.raises(HTTPException) as exc:
            store.authenticate("bob", "wrong-password-1234", "127.0.0.1")
        assert exc.value.status_code == 401

    # 10th attempt with correct password succeeds and resets the user rate-limit bucket.
    authed = store.authenticate("bob", TEST_PASSWORD, "127.0.0.1")
    assert authed["username"] == "bob"

    with pytest.raises(HTTPException) as exc:
        store.authenticate("bob", "wrong-password-1234", "127.0.0.1")
    assert exc.value.status_code == 401


def test_auth_store_reserve_cloud_enforces_zero_and_daily_limit(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    user = store.create_user("carol", TEST_PASSWORD, role="member", must_change=False)

    with pytest.raises(HTTPException) as exc:
        store.reserve_cloud(user["id"], 0)
    assert exc.value.status_code == 429

    store.reserve_cloud(user["id"], 1)
    with pytest.raises(HTTPException) as exc:
        store.reserve_cloud(user["id"], 1)
    assert exc.value.status_code == 429


def test_auth_store_expires_old_sessions(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    user = store.create_user("dave", TEST_PASSWORD, role="member", must_change=False)
    token = store.issue(user["id"])
    with store.connection() as db:
        db.execute("UPDATE sessions SET expires_at=?", (time.time() - 10,))
    assert store.session(token) is None


def _build_middleware_app(tmp_path):
    app = FastAPI()
    app.state.settings = Settings(data_dir=tmp_path, model_url="http://127.0.0.1:8080", model_id="qwen3.5-9b")
    app.state.auth = AuthStore(tmp_path / "auth.sqlite3")
    app.state.store = Store(tmp_path / "app.sqlite3")
    app.add_middleware(AuthMiddleware)

    @app.get("/public")
    def public_page():
        return {"ok": True}

    @app.get("/api/health")
    def api_health():
        return {"status": "ok"}

    @app.post("/api/conversations")
    def create_conv():
        return {"created": True}

    return app


def test_auth_middleware_passthrough_and_security_headers(tmp_path):
    app = _build_middleware_app(tmp_path)
    client = TestClient(app)

    non_api = client.get("/public")
    assert non_api.status_code == 200
    assert "x-content-type-options" not in non_api.headers

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers["cache-control"] == "no-store"
    assert health.headers["x-content-type-options"] == "nosniff"


def test_auth_middleware_blocks_cross_site_and_non_json_writes(tmp_path):
    app = _build_middleware_app(tmp_path)
    user = app.state.auth.create_user("alice", TEST_PASSWORD, role="admin", must_change=False)
    token = app.state.auth.issue(user["id"])
    client = TestClient(app)
    client.cookies.set(COOKIE, token)

    cross_site = client.post("/api/conversations", headers={"sec-fetch-site": "cross-site"})
    assert cross_site.status_code == 403

    bad_origin = client.post("/api/conversations", headers={"origin": "https://evil.example"})
    assert bad_origin.status_code == 403

    bad_ct = client.post("/api/conversations", content="a=1", headers={"content-type": "text/plain"})
    assert bad_ct.status_code == 415

    empty_post = client.post("/api/conversations")
    assert empty_post.status_code == 200


def _sample_png_data_uri() -> str:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (12, 34, 56)).save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def test_media_save_image_valid_and_invalid(tmp_path):
    filename = save_image(_sample_png_data_uri(), tmp_path)
    assert filename.endswith(".png")
    assert (tmp_path / filename).is_file()

    with pytest.raises(HTTPException) as bad_prefix:
        save_image("data:image/gif;base64,AAAA", tmp_path)
    assert bad_prefix.value.status_code == 422

    with pytest.raises(HTTPException) as corrupt:
        save_image("data:image/png;base64,bm90LWEtcG5n", tmp_path)
    assert corrupt.value.status_code == 422


def test_media_vision_capability_reply_variants():
    local_on = {"provider": "local", "vision": True, "context_size": 32768, "model_id": "qwen3.5-9b"}
    local_off = {**local_on, "vision": False}
    cloud_on = CloudConfig(base_url="https://api.example.com", model_id="m1", image_input=True)
    cloud_off = CloudConfig(base_url="https://api.example.com", model_id="m1", image_input=False)

    assert "启用视觉能力" in match_vision_capability_reply("你可以识图吗？", False, local_on, None)
    assert "未启用视觉能力" in match_vision_capability_reply("你能看图吗", False, local_off, None)
    assert "支持图片输入" in match_vision_capability_reply("你可以识别我上传的图片吗？", False, local_on, cloud_on)
    assert "未配置图片输入能力" in match_vision_capability_reply("你支持看图吗", False, local_off, cloud_off)
    assert match_vision_capability_reply("你可以识图吗？", True, local_on, None) is None
    assert match_vision_capability_reply("解释 KV cache", False, local_on, None) is None


def test_media_model_messages_skips_incomplete_history_and_encodes_image(tmp_path):
    filename = save_image(_sample_png_data_uri(), tmp_path)
    settings = Settings(data_dir=tmp_path, model_url="http://127.0.0.1:8080", model_id="qwen3.5-9b")
    runtime = {"provider": "local", "vision": True, "context_size": 32768, "model_id": "qwen3.5-9b"}
    assert "32768 tokens" in build_system_prompt(settings, runtime)
    conversation = {
        "messages": [
            {"id": "u1", "request_id": "r1", "role": "user", "content": "失败回合", "image": None},
            {"id": "a1", "request_id": "r1", "role": "assistant", "content": "", "status": "error"},
            {"id": "u2", "request_id": "r2", "role": "user", "content": "成功回合", "image": None},
            {"id": "a2", "request_id": "r2", "role": "assistant", "content": "历史回答", "status": "completed"},
            {"id": "u3", "request_id": "r3", "role": "user", "content": "", "image": filename},
        ]
    }
    built = model_messages(conversation, "u3", tmp_path, settings, runtime)
    assert [m["role"] for m in built] == ["system", "user", "assistant", "user"]
    assert built[1]["content"] == "成功回合"
    assert built[2]["content"] == "历史回答"
    assert built[3]["content"][0]["text"] == "请描述这张图片。"
    assert built[3]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_runtime_probe_local_status_logs_warning_on_failure(tmp_path, caplog):
    settings = Settings(data_dir=tmp_path, model_url="http://127.0.0.1:8080", model_id="qwen3.5-9b")

    def failing_handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    async def run():
        async with httpx.AsyncClient(base_url=settings.model_url, transport=httpx.MockTransport(failing_handler)) as client:
            return await probe_local_status(client, settings, active_count=1)

    with caplog.at_level(logging.WARNING, logger="personal_qwen.runtime"):
        status = asyncio.run(run())

    assert status["online"] is False
    assert status["ready"] is False
    assert status["image_input"] is False
    assert status["active_requests"] == 1
    assert any("Local model status probe failed" in rec.message for rec in caplog.records)


def test_runtime_fetch_local_and_cloud_public_limits(tmp_path):
    settings = Settings(data_dir=tmp_path, model_url="http://127.0.0.1:8080", model_id="qwen3.5-9b", deployment="ecs")

    def ok_handler(request):
        if request.url.path == "/props":
            return httpx.Response(200, json={"modalities": {"vision": True}, "default_generation_settings": {"n_ctx": 16384}})
        return httpx.Response(404)

    async def run():
        async with httpx.AsyncClient(base_url=settings.model_url, transport=httpx.MockTransport(ok_handler)) as client:
            return await fetch_local_runtime(client, settings)

    info = asyncio.run(run())
    assert info == {"vision": True, "context_size": 16384, "provider": "local", "model_id": "qwen3.5-9b"}

    cloud = CloudRegistry(tmp_path)
    cloud.save(CloudConfig(base_url="https://api.example.com/v1", model_id="m1", default_output_tokens=4096, max_output_tokens=8192))
    admin_view = build_cloud_public(cloud, settings, {"role": "admin"})
    member_view = build_cloud_public(cloud, settings, {"role": "member"})
    assert "docker compose" in admin_view["credential_command"]
    assert admin_view["credential_location"] == "云服务器终端"
    assert "credential_command" not in member_view
    assert member_view["max_output_tokens"] == 8192
    assert member_view["default_output_tokens"] == 4096


def test_settings_load_parses_optional_member_cloud_quota(monkeypatch):
    monkeypatch.delenv("PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS", raising=False)
    assert Settings.load().member_cloud_daily_requests is None
    monkeypatch.setenv("PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS", "0")
    assert Settings.load().member_cloud_daily_requests is None
    monkeypatch.setenv("PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS", "5")
    assert Settings.load().member_cloud_daily_requests == 5


def test_runtime_probe_cloud_connection_handles_404_and_network_error(tmp_path):
    cloud = CloudRegistry(tmp_path)
    cloud.save(CloudConfig(base_url="https://api.example.com/v1", model_id="m1"))
    cloud.set_key("sk-test-key")

    async def check_with(handler):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await probe_cloud_connection(cloud, client)

    not_supported = asyncio.run(check_with(lambda req: httpx.Response(404)))
    assert not_supported["connection"]["ok"] is False
    assert "未提供模型列表接口" in not_supported["connection"]["message"]

    def net_err(req):
        raise httpx.ConnectError("down", request=req)

    failed = asyncio.run(check_with(net_err))
    assert failed["connection"]["ok"] is False
    assert "无法验证云端连接" in failed["connection"]["message"]


def test_generation_sse_event_and_metrics_shape():
    encoded = sse_event("token", {"delta": "你好"})
    assert encoded == 'event: token\ndata: {"delta": "你好"}\n\n'

    settings = Settings(data_dir=Path("/tmp"), model_url="http://127.0.0.1:8080", model_id="qwen3.5-9b")
    cloud = CloudRegistry(Path("/tmp"))
    manager = GenerationManager(settings, cloud, Path("/tmp"))
    assert manager.active_count == 0


def test_generation_manager_enforces_user_and_global_concurrency(tmp_path):
    settings = Settings(data_dir=tmp_path, model_url="http://127.0.0.1:8080", model_id="qwen3.5-9b", max_active_requests=1)
    manager = GenerationManager(settings, CloudRegistry(tmp_path), tmp_path)
    manager.active["c1"] = {"task": None, "message_id": "m1", "owner_id": "u1"}

    with pytest.raises(HTTPException) as same_user:
        manager._check_concurrency("c2", "u1")
    assert same_user.value.status_code == 429
    assert "已有一条回答正在生成" in same_user.value.detail

    with pytest.raises(HTTPException) as global_full:
        manager._check_concurrency("c2", "u2")
    assert global_full.value.status_code == 429
    assert "当前生成任务已满" in global_full.value.detail


def test_routes_module_and_app_backward_compatible_exports(tmp_path):
    settings = Settings(data_dir=tmp_path, model_url="http://127.0.0.1:8080", model_id="qwen3.5-9b")
    cloud = CloudRegistry(tmp_path)
    manager = GenerationManager(settings, cloud, tmp_path)
    router = create_api_router(settings, cloud, manager, tmp_path)
    paths = {route.path for route in router.routes}
    assert {
        "/api/health",
        "/api/status",
        "/api/cloud",
        "/api/cloud/test",
        "/api/conversations",
        "/api/conversations/{conversation_id}",
        "/api/conversations/{conversation_id}/stop",
        "/api/conversations/{conversation_id}/messages",
        "/api/images/{name}",
    }.issubset(paths)
    assert ChatInput().content == ""
    assert CreateInput().provider == "local"
    assert RenameInput(title="test").title == "test"
    for symbol in ("app", "create_app", "save_image", "model_messages", "event"):
        assert hasattr(app_module, symbol)


def test_backend_source_quality_gate_function_length_and_no_empty_excepts():
    backend_dir = Path(__file__).resolve().parent.parent
    oversized = []
    empty_excepts = []
    for path in sorted(backend_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                if length > 50:
                    oversized.append((path.name, node.name, length))
            if isinstance(node, ast.ExceptHandler):
                if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                    empty_excepts.append((path.name, node.lineno))
    assert oversized == [], f"Functions exceeding 50 lines: {oversized}"
    assert empty_excepts == [], f"Empty except: pass blocks found: {empty_excepts}"





