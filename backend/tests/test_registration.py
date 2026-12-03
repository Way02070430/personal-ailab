from concurrent.futures import ThreadPoolExecutor
import sqlite3

from fastapi import HTTPException
import pytest

from backend.auth_store import AuthStore
from backend.tests.helpers import TEST_PASSWORD


def _make_store_with_admin(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    admin = store.create_user("admin", TEST_PASSWORD, role="admin", must_change=False)
    return store, admin


def test_legacy_auth_db_migrates_without_consuming_quota(tmp_path):
    db_path = tmp_path / "auth.sqlite3"
    with sqlite3.connect(db_path) as db:
        db.executescript("""
            CREATE TABLE users (
                id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL, role TEXT NOT NULL,
                disabled INTEGER NOT NULL DEFAULT 0,
                must_change_password INTEGER NOT NULL DEFAULT 1,
                created_at REAL NOT NULL
            );
            INSERT INTO users VALUES('a1','admin','hash','admin',0,0,1.0);
            INSERT INTO users VALUES('m1','alice','hash','member',0,0,2.0);
        """)

    store = AuthStore(db_path)
    status = store.registration_status()
    assert status == {"enabled": True, "quota": 10, "used": 0, "remaining": 10, "open": True}
    users = {u["username"]: u for u in store.users()}
    assert users["admin"]["source"] == "admin"
    assert users["alice"]["source"] == "admin"


def test_registration_fail_closed_before_admin_bootstrap(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    status = store.registration_status()
    assert status["enabled"] is True
    assert status["quota"] == 10
    assert status["open"] is False

    with pytest.raises(HTTPException) as exc:
        store.register_user("newuser", TEST_PASSWORD, "203.0.113.10")
    assert exc.value.status_code == 403
    assert store.users() == []


def test_self_registration_quota_accounting_and_no_refund_on_disable(tmp_path):
    store, _ = _make_store_with_admin(tmp_path)
    store.create_user("invited", TEST_PASSWORD, role="member", must_change=True)
    assert store.registration_status()["used"] == 0

    created = store.register_user("New_User.1", TEST_PASSWORD, "203.0.113.1")
    assert created["username"] == "new_user.1"
    assert created["role"] == "member"
    assert created["disabled"] is False
    assert created["must_change_password"] is False
    assert created["source"] == "self"

    status = store.registration_status()
    assert status == {"enabled": True, "quota": 10, "used": 1, "remaining": 9, "open": True}

    store.disable(created["id"], True)
    assert store.registration_status()["used"] == 1
    assert store.registration_status()["remaining"] == 9


def test_duplicate_and_invalid_registration_do_not_consume_quota(tmp_path):
    store, _ = _make_store_with_admin(tmp_path)
    store.register_user("alice", TEST_PASSWORD, "203.0.113.2")

    with pytest.raises(HTTPException) as dup:
        store.register_user("alice", TEST_PASSWORD, "203.0.113.3")
    assert dup.value.status_code == 409

    with pytest.raises(HTTPException) as bad_user:
        store.register_user("ab", TEST_PASSWORD, "203.0.113.4")
    assert bad_user.value.status_code == 422

    with pytest.raises(HTTPException) as bad_pass:
        store.register_user("charlie", "short11char", "203.0.113.5")
    assert bad_pass.value.status_code == 422

    assert store.registration_status()["used"] == 1


def test_concurrent_registration_never_exceeds_quota(tmp_path):
    store, _ = _make_store_with_admin(tmp_path)
    store.update_registration(True, 4)

    def attempt(index: int):
        try:
            store.register_user(f"user{index:02d}", TEST_PASSWORD, f"198.51.100.{index + 1}")
            return 201
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(attempt, range(10)))

    assert results.count(201) == 4
    assert results.count(403) == 6
    assert store.registration_status() == {
        "enabled": True,
        "quota": 4,
        "used": 4,
        "remaining": 0,
        "open": False,
    }


def test_registration_rate_limits_persist_across_restarts(tmp_path):
    store, _ = _make_store_with_admin(tmp_path)
    store.register_user("ipuser1", TEST_PASSWORD, "203.0.113.50")
    store.register_user("ipuser2", TEST_PASSWORD, "203.0.113.50")

    reloaded = AuthStore(tmp_path / "auth.sqlite3")
    with pytest.raises(HTTPException) as ok_limited:
        reloaded.register_user("ipuser3", TEST_PASSWORD, "203.0.113.50")
    assert ok_limited.value.status_code == 429

    for idx in range(5):
        with pytest.raises(HTTPException) as dup:
            reloaded.register_user("ipuser1", TEST_PASSWORD, "203.0.113.60")
        assert dup.value.status_code == 409, f"attempt {idx}"

    with pytest.raises(HTTPException) as try_limited:
        reloaded.register_user("freshuser", TEST_PASSWORD, "203.0.113.60")
    assert try_limited.value.status_code == 429


def test_update_registration_controls_and_validation(tmp_path):
    store, _ = _make_store_with_admin(tmp_path)
    store.register_user("first", TEST_PASSWORD, "203.0.113.70")
    store.register_user("second", TEST_PASSWORD, "203.0.113.71")

    closed = store.update_registration(False, 10)
    assert closed == {"enabled": False, "quota": 10, "used": 2, "remaining": 8, "open": False}
    with pytest.raises(HTTPException) as exc:
        store.register_user("third", TEST_PASSWORD, "203.0.113.72")
    assert exc.value.status_code == 403

    capped = store.update_registration(True, 1)
    assert capped == {"enabled": True, "quota": 1, "used": 2, "remaining": 0, "open": False}
    with pytest.raises(HTTPException) as full:
        store.register_user("third", TEST_PASSWORD, "203.0.113.73")
    assert full.value.status_code == 403

    for bad_quota in (-1, 10001):
        with pytest.raises(HTTPException) as invalid:
            store.update_registration(True, bad_quota)
        assert invalid.value.status_code == 422
