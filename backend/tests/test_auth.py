import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
import sqlite3
import threading

import anyio
from fastapi.testclient import TestClient
import httpx
from PIL import Image
import pytest

from backend.app import create_app
from backend.auth import AuthStore, COOKIE
from backend.providers import CloudConfig, CloudRegistry
from backend.settings import Settings
from backend.store import Store
from backend.tests.helpers import TEST_PASSWORD


def setup(tmp_path, **settings):
    auth = AuthStore(tmp_path / "auth.sqlite3")
    admin = auth.create_user("admin", TEST_PASSWORD, role="admin", must_change=False)
    alice = auth.create_user("alice", TEST_PASSWORD, must_change=False)
    bob = auth.create_user("bob", TEST_PASSWORD, must_change=False)
    calls = []
    def handler(request):
        calls.append(request)
        if request.url.path == "/props":
            return httpx.Response(200, json={"modalities": {"vision": True}})
        payload = {"choices": [{"delta": {"content": "mock answer"}, "finish_reason": "stop"}]}
        return httpx.Response(200, text="data: " + json.dumps(payload) + "\n\ndata: [DONE]\n\n")
    app = create_app(Settings(tmp_path, "http://local", "local", **settings), httpx.MockTransport(handler), httpx.MockTransport(handler))
    return app, auth, admin, alice, bob, calls


def login(client, username="admin", password=TEST_PASSWORD):
    result = client.post("/api/auth/login", json={"username": username, "password": password})
    assert result.status_code == 200, result.text
    return result


def test_fail_closed_before_bootstrap_and_anonymous_access(tmp_path):
    with TestClient(create_app(Settings(tmp_path, "http://local", "local"))) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/auth/me").json() == {
            "user": None,
            "setup_required": True,
            "registration_open": False,
        }
        for path in ("/api/conversations", "/api/cloud", "/api/status", "/api/images/" + "a" * 32 + ".png"):
            assert client.get(path).status_code == 401
        assert client.post("/api/conversations").status_code == 401
        assert client.post("/api/auth/register", json={"username": "attacker", "password": TEST_PASSWORD}).status_code == 403


def test_owner_isolation_all_operations_and_images(tmp_path):
    app, auth, admin, alice, bob, calls = setup(tmp_path)
    image = io.BytesIO(); Image.new("RGB", (8, 8), "red").save(image, "PNG")
    uri = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
    with TestClient(app) as client:
        login(client, "alice")
        cid = client.post("/api/conversations", json={"owner_id": bob["id"]}).json()["id"]
        assert client.post(f"/api/conversations/{cid}/messages", json={"image": uri}).status_code == 200
        conversation = client.get(f"/api/conversations/{cid}").json()
        assert conversation["owner_id"] == alice["id"]
        image_url = conversation["messages"][0]["image_url"]
        assert client.get(image_url).status_code == 200
        for other in ("bob", "admin"):
            login(client, other)
            assert client.get("/api/conversations").json() == []
            assert client.get(image_url).status_code == 404
            for method, suffix, body in (("GET", "", None), ("PATCH", "", {"title": "stolen"}), ("DELETE", "", None), ("POST", "/stop", None), ("POST", "/messages", {"content": "stolen"})):
                assert client.request(method, f"/api/conversations/{cid}{suffix}", json=body).status_code == 404
        login(client, "alice")
        assert client.delete(f"/api/conversations/{cid}").status_code == 204
        assert client.get(image_url).status_code == 404


def test_admin_permissions_and_account_disable_revokes_sessions(tmp_path):
    app, auth, admin, alice, bob, calls = setup(tmp_path)
    with TestClient(app) as client:
        login(client, "alice")
        token = client.cookies.get(COOKIE)
        assert client.get("/api/admin/users").status_code == 403
        assert client.post("/api/admin/users", json={"username": "evil", "password": TEST_PASSWORD}).status_code == 403
        assert client.put("/api/cloud", json={}).status_code == 403
        assert client.post("/api/cloud/test").status_code == 403
        login(client)
        token = auth.issue(alice["id"])
        created = client.post("/api/admin/users", json={"username": "carol", "password": TEST_PASSWORD, "role": "admin"})
        assert created.status_code == 201 and created.json()["role"] == "member"
        assert "password_hash" not in created.text and TEST_PASSWORD not in created.text
        assert client.patch(f"/api/admin/users/{admin['id']}", json={"disabled": True}).status_code == 422
        assert client.patch(f"/api/admin/users/{alice['id']}", json={"disabled": True}).status_code == 204
        assert auth.session(token) is None
        assert client.post("/api/auth/login", json={"username": "alice", "password": TEST_PASSWORD}).status_code == 401
        assert client.patch(f"/api/admin/users/{alice['id']}", json={"disabled": False}).status_code == 204
        assert auth.session(token) is None


def test_first_login_password_change_and_logout_session_rotation(tmp_path):
    app, auth, *_ = setup(tmp_path)
    auth.create_user("newstudent", TEST_PASSWORD)
    with TestClient(app) as client:
        response = login(client, "newstudent")
        assert response.json()["user"]["must_change_password"]
        cookie = response.headers["set-cookie"]
        assert "HttpOnly" in cookie and "SameSite=strict" in cookie
        assert client.get("/api/conversations").status_code == 403
        old = client.cookies.get(COOKIE)
        assert client.put("/api/auth/password", json={"current_password": TEST_PASSWORD, "new_password": "a-new-test-password-123"}).status_code == 204
        assert auth.session(old) is None
        assert client.get("/api/conversations").status_code == 401
        login(client, "newstudent", "a-new-test-password-123")
        assert client.get("/api/conversations").status_code == 200
        previous = client.cookies.get(COOKIE)
        login(client, "newstudent", "a-new-test-password-123")
        assert auth.session(previous) is None
        current = client.cookies.get(COOKIE)
        assert client.post("/api/auth/logout").status_code == 204
        assert auth.session(current) is None


def test_csrf_and_secure_cookies_and_no_password_echo(tmp_path):
    app, auth, *_ = setup(tmp_path, secure_cookies=True)
    with TestClient(app, base_url="https://platform.example") as client:
        assert client.post("/api/auth/login", json={"username": "admin", "password": TEST_PASSWORD}, headers={"Origin": "https://evil.example"}).status_code == 403
        assert client.post("/api/auth/login", data={"username": "admin", "password": TEST_PASSWORD}).status_code == 415
        assert "Secure" in login(client).headers["set-cookie"]
        assert client.post("/api/conversations", headers={"Origin": "https://evil.example"}).status_code == 403
        assert client.post("/api/conversations", headers={"Origin": "https://platform.example"}).status_code == 201
        bad = client.post("/api/admin/users", json={"username": "carol", "password": "secret"})
        assert bad.status_code == 422 and "secret" not in bad.text


def test_ecs_cookie_and_admin_credential_instructions(tmp_path):
    app, auth, *_ = setup(tmp_path, session_cookie="qwen_ecs_session", deployment="ecs")
    with TestClient(app) as client:
        response = login(client)
        assert response.headers["set-cookie"].startswith("qwen_ecs_session=")
        assert client.get("/api/conversations").status_code == 200
        config = client.get("/api/cloud").json()
        assert config["credential_location"] == "云服务器终端"
        assert config["credential_command"].startswith("docker compose ")
        token = client.cookies.get("qwen_ecs_session")
        assert client.post("/api/auth/logout").status_code == 204
        assert auth.session(token) is None
        login(client, "alice")
        assert "credential_command" not in client.get("/api/cloud").json()


def test_login_rate_limit_and_expiration(tmp_path):
    app, auth, *_ = setup(tmp_path)
    with TestClient(app) as client:
        for _ in range(10):
            assert client.post("/api/auth/login", json={"username": "unknown", "password": "bad"}).status_code == 401
        assert client.post("/api/auth/login", json={"username": "unknown", "password": "bad"}).status_code == 429
        login(client)
        with auth.connection() as db:
            db.execute("UPDATE sessions SET expires_at=0")
        assert client.get("/api/conversations").status_code == 401


def test_legacy_history_backup_and_admin_assignment(tmp_path):
    store = Store(tmp_path / "app.sqlite3")
    cid = store.create()["id"]
    store.prepare(cid, "旧问题")
    # Simulate the pre-account schema, triggering the backup path.
    with store.connection() as db:
        db.execute("DROP INDEX conversations_owner")
        db.execute("ALTER TABLE conversations DROP COLUMN owner_id")
    app, auth, admin, *_ = setup(tmp_path)
    with TestClient(app) as client:
        login(client)
        saved = client.get(f"/api/conversations/{cid}").json()
        assert saved["owner_id"] == admin["id"] and saved["messages"][0]["content"] == "旧问题"
        login(client, "alice")
        assert client.get(f"/api/conversations/{cid}").status_code == 404
    backups = list((tmp_path / "backups").glob("before-accounts-*.sqlite3"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as db:
        assert db.execute("SELECT content FROM messages WHERE role='user'").fetchone()[0] == "旧问题"


def test_member_cloud_unlimited_by_default_and_optional_daily_quota(tmp_path):
    app, auth, admin, alice, bob, calls = setup(tmp_path)
    registry = CloudRegistry(tmp_path)
    registry.save(CloudConfig(base_url="https://cloud.example/v1", model_id="mock-cloud", context_size=131072))
    registry.set_key("dummy-never-real")
    with TestClient(app) as client:
        login(client, "alice")
        status = client.get("/api/status?provider=cloud").json()
        assert status["max_output_tokens"] is None
        assert status["default_output_tokens"] is None
        cid = client.post("/api/conversations", json={"provider": "cloud"}).json()["id"]
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "question"}).status_code == 200
        assert "max_tokens" not in json.loads(calls[-1].content)
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "long", "max_tokens": 32768}).status_code == 200
        assert json.loads(calls[-1].content)["max_tokens"] == 32768
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "another"}).status_code == 200
        login(client)
        assert client.get("/api/status?provider=cloud").json()["max_output_tokens"] is None

    # Explicit positive member_cloud_daily_requests still enforces SQLite-backed daily quota.
    quota_dir = tmp_path / "quota"
    quota_app, quota_auth, _, quota_alice, _, _ = setup(quota_dir, member_cloud_daily_requests=1)
    quota_registry = CloudRegistry(quota_dir)
    quota_registry.save(CloudConfig(base_url="https://cloud.example/v1", model_id="mock-cloud"))
    quota_registry.set_key("dummy-never-real")
    with TestClient(quota_app) as client:
        login(client, "alice")
        cid = client.post("/api/conversations", json={"provider": "cloud"}).json()["id"]
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "first"}).status_code == 200
        assert client.post(f"/api/conversations/{cid}/messages", json={"content": "second"}).status_code == 429
    with pytest.raises(Exception) as denied:
        AuthStore(quota_dir / "auth.sqlite3").reserve_cloud(quota_alice["id"], 1)
    assert denied.value.status_code == 429


def test_one_active_generation_per_user_and_foreign_stop_cannot_cancel(tmp_path):
    app, auth, admin, alice, *_ = setup(tmp_path, max_active_requests=1)
    started = threading.Event()
    class Slow(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'data: {"choices":[{"delta":{"content":"partial"}}]}\n\n'
            started.set()
            await anyio.sleep(30)
    def handler(request):
        if request.url.path == "/props":
            return httpx.Response(200, json={"modalities": {"vision": True}})
        return httpx.Response(200, stream=Slow())
    app = create_app(app.state.settings, httpx.MockTransport(handler))
    with TestClient(app) as client:
        login(client, "alice")
        cid = client.post("/api/conversations").json()["id"]
        second = client.post("/api/conversations").json()["id"]
        with ThreadPoolExecutor() as executor:
            pending = executor.submit(client.post, f"/api/conversations/{cid}/messages", json={"content": "wait"})
            assert started.wait(5)
            assert client.post(f"/api/conversations/{second}/messages", json={"content": "duplicate"}).status_code == 429
            other_token = auth.issue(admin["id"])
            assert client.post(f"/api/conversations/{cid}/stop", headers={"Cookie": COOKIE + "=" + other_token}).status_code == 404
            other_headers = {"Cookie": COOKIE + "=" + other_token}
            other_cid = client.post("/api/conversations", headers=other_headers).json()["id"]
            assert client.post(f"/api/conversations/{other_cid}/messages", json={"content": "global limit"}, headers=other_headers).status_code == 429
            assert client.post(f"/api/conversations/{cid}/stop").status_code == 200
            assert "event: done" in pending.result(timeout=5).text


def test_public_registration_api_direct_login_csrf_and_isolation(tmp_path):
    app, auth, admin, alice, bob, calls = setup(tmp_path)
    with TestClient(app) as client:
        me = client.get("/api/auth/me").json()
        assert me == {"user": None, "setup_required": False, "registration_open": True}
        assert "quota" not in me and "remaining" not in me and "used" not in me

        assert client.post(
            "/api/auth/register",
            json={"username": "csrfuser", "password": TEST_PASSWORD},
            headers={"Sec-Fetch-Site": "cross-site"},
        ).status_code == 403
        assert client.post(
            "/api/auth/register",
            content="username=raw",
            headers={"Content-Type": "text/plain"},
        ).status_code == 415

        reg = client.post("/api/auth/register", json={"username": "interviewer1", "password": TEST_PASSWORD})
        assert reg.status_code == 201, reg.text
        user = reg.json()["user"]
        assert user["username"] == "interviewer1"
        assert user["role"] == "member"
        assert user["must_change_password"] is False
        assert user["source"] == "self"
        assert COOKIE in reg.cookies

        cid = client.post("/api/conversations").json()["id"]
        assert client.get(f"/api/conversations/{cid}").status_code == 200
        assert client.get("/api/admin/registration").status_code == 403
        assert client.put("/api/admin/registration", json={"enabled": False, "quota": 5}).status_code == 403


def test_admin_registration_endpoints_and_quota_exhaustion(tmp_path):
    app, auth, admin, alice, bob, calls = setup(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/admin/registration").status_code == 401
        login(client, "alice")
        assert client.get("/api/admin/registration").status_code == 403
        login(client, "admin")
        assert client.get("/api/admin/registration").json() == {
            "enabled": True,
            "quota": 10,
            "used": 0,
            "remaining": 10,
            "open": True,
        }
        updated = client.put("/api/admin/registration", json={"enabled": True, "quota": 1})
        assert updated.status_code == 200
        assert updated.json() == {"enabled": True, "quota": 1, "used": 0, "remaining": 1, "open": True}

    with TestClient(app, client=("127.0.0.1", 50000)) as anon:
        assert anon.post(
            "/api/auth/register",
            json={"username": "slot1", "password": TEST_PASSWORD},
            headers={"X-Forwarded-For": "198.51.100.11"},
        ).status_code == 201
        assert anon.post("/api/auth/logout").status_code == 204
        assert anon.get("/api/auth/me").json()["registration_open"] is False
        assert anon.post(
            "/api/auth/register",
            json={"username": "slot2", "password": TEST_PASSWORD},
            headers={"X-Forwarded-For": "198.51.100.12"},
        ).status_code == 403

    with TestClient(app) as client:
        login(client, "admin")
        assert client.put("/api/admin/registration", json={"enabled": False, "quota": 5}).json()["open"] is False
        client.post("/api/auth/logout")
        assert client.get("/api/auth/me").json()["registration_open"] is False
        assert client.post(
            "/api/auth/register",
            json={"username": "slot2", "password": TEST_PASSWORD},
        ).status_code == 403


def test_trusted_loopback_proxy_client_ip_rate_limiting(tmp_path):
    app, auth, admin, alice, bob, calls = setup(tmp_path)
    with TestClient(app, client=("127.0.0.1", 50000)) as proxied:
        for idx in range(2):
            res = proxied.post(
                "/api/auth/register",
                json={"username": f"proxied{idx}", "password": TEST_PASSWORD},
                headers={"X-Forwarded-For": f"10.0.0.{idx}, 203.0.113.88"},
            )
            assert res.status_code == 201, res.text
        blocked = proxied.post(
            "/api/auth/register",
            json={"username": "proxied2", "password": TEST_PASSWORD},
            headers={"X-Forwarded-For": "10.0.0.99, 203.0.113.88"},
        )
        assert blocked.status_code == 429
        other_ip = proxied.post(
            "/api/auth/register",
            json={"username": "proxied3", "password": TEST_PASSWORD},
            headers={"X-Forwarded-For": "203.0.113.89"},
        )
        assert other_ip.status_code == 201

    with TestClient(app, client=("192.0.2.44", 50000)) as direct:
        for idx in range(2):
            res = direct.post(
                "/api/auth/register",
                json={"username": f"direct{idx}", "password": TEST_PASSWORD},
                headers={"X-Forwarded-For": f"198.51.100.{idx + 1}"},
            )
            assert res.status_code == 201, res.text
        spoofed = direct.post(
            "/api/auth/register",
            json={"username": "direct2", "password": TEST_PASSWORD},
            headers={"X-Forwarded-For": "198.51.100.99"},
        )
        assert spoofed.status_code == 429
