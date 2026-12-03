"""SQLite account, session, rate-limit, and cloud quota persistence."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from uuid import uuid4

from fastapi import HTTPException

from .store import Store

COOKIE = "qwen_session"
SESSION_SECONDS = 7 * 24 * 3600
PASSWORD_WORKERS = threading.BoundedSemaphore(2)
DEFAULT_REGISTRATION_QUOTA = 10
MAX_REGISTRATION_QUOTA = 10000
REGISTER_TRY_LIMIT = 5
REGISTER_OK_LIMIT = 2


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _validate_username(username: str) -> str:
    cleaned = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,31}", cleaned):
        raise HTTPException(422, "用户名需为 3～32 位小写字母、数字、下划线、点或短横线。")
    return cleaned


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    with PASSWORD_WORKERS:
        value = hashlib.scrypt(
            password.encode(),
            salt=bytes.fromhex(salt),
            n=32768,
            r=8,
            p=3,
            maxmem=64 * 1024 * 1024,
        ).hex()
    return f"scrypt$32768$8$3${salt}${value}"


def verify_password(password, encoded):
    salt = encoded.split("$")[-2]
    return hmac.compare_digest(password_hash(password, salt), encoded)


def valid_password(password):
    if not 12 <= len(password) <= 128:
        raise HTTPException(422, "密码需要 12～128 个字符。")


class AuthStore:
    connection = Store.connection

    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        os.chmod(path, 0o600)
        self.dummy_hash = password_hash("unused-constant-time-login-check")

    def _init_schema(self):
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, role TEXT NOT NULL,
                    disabled INTEGER NOT NULL DEFAULT 0,
                    must_change_password INTEGER NOT NULL DEFAULT 1,
                    created_at REAL NOT NULL,
                    source TEXT NOT NULL DEFAULT 'admin'
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS login_attempts (
                    bucket TEXT PRIMARY KEY, started_at REAL NOT NULL, attempts INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cloud_usage (
                    user_id TEXT NOT NULL, day TEXT NOT NULL, requests INTEGER NOT NULL,
                    PRIMARY KEY(user_id, day)
                );
                CREATE TABLE IF NOT EXISTS registration_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    enabled INTEGER NOT NULL DEFAULT 1,
                    quota INTEGER NOT NULL DEFAULT 10,
                    updated_at REAL NOT NULL
                );
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(users)")}
            if "source" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN source TEXT NOT NULL DEFAULT 'admin'")
            db.execute(
                "INSERT OR IGNORE INTO registration_settings(id, enabled, quota, updated_at) VALUES(1, 1, ?, ?)",
                (DEFAULT_REGISTRATION_QUOTA, time.time()),
            )

    @staticmethod
    def public(row):
        result = {name: row[name] for name in ("id", "username", "role", "disabled", "must_change_password")}
        result.update(
            disabled=bool(row["disabled"]),
            must_change_password=bool(row["must_change_password"]),
            source=row["source"] if "source" in row.keys() else "admin",
        )
        return result

    def first_admin(self):
        with self.connection() as db:
            row = db.execute("SELECT id FROM users WHERE role='admin' ORDER BY created_at LIMIT 1").fetchone()
        return row[0] if row else None

    def create_user(self, username, password, role="member", must_change=True):
        username = _validate_username(username)
        valid_password(password)
        encoded = password_hash(password)
        try:
            with self.connection() as db:
                uid = uuid4().hex
                db.execute(
                    "INSERT INTO users(id,username,password_hash,role,must_change_password,created_at,source) "
                    "VALUES(?,?,?,?,?,?,'admin')",
                    (uid, username, encoded, role, int(must_change), time.time()),
                )
                row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        except sqlite3.IntegrityError:
            raise HTTPException(409, "该用户名已存在。") from None
        return self.public(row)

    @staticmethod
    def _read_registration_state(db):
        has_admin = db.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone() is not None
        row = db.execute("SELECT enabled, quota FROM registration_settings WHERE id=1").fetchone()
        used = db.execute("SELECT COUNT(*) FROM users WHERE source='self'").fetchone()[0]
        enabled = bool(row["enabled"])
        quota = int(row["quota"])
        return {
            "enabled": enabled,
            "quota": quota,
            "used": used,
            "remaining": max(0, quota - used),
            "open": bool(has_admin and enabled and used < quota),
        }

    def registration_status(self):
        with self.connection() as db:
            return self._read_registration_state(db)

    def update_registration(self, enabled: bool, quota: int):
        if not 0 <= quota <= MAX_REGISTRATION_QUOTA:
            raise HTTPException(422, f"注册名额上限需在 0～{MAX_REGISTRATION_QUOTA} 之间。")
        with self.connection() as db:
            db.execute(
                "UPDATE registration_settings SET enabled=?, quota=?, updated_at=? WHERE id=1",
                (int(enabled), int(quota), time.time()),
            )
            return self._read_registration_state(db)

    @staticmethod
    def _assert_registration_open(db):
        if db.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone() is None:
            raise HTTPException(403, "系统尚未完成管理员初始化，暂不开放注册。")
        row = db.execute("SELECT enabled, quota FROM registration_settings WHERE id=1").fetchone()
        if not row["enabled"]:
            raise HTTPException(403, "当前暂未开放新用户注册。")
        used = db.execute("SELECT COUNT(*) FROM users WHERE source='self'").fetchone()[0]
        if used >= row["quota"]:
            raise HTTPException(403, "新用户注册名额已满。")

    @staticmethod
    def _bucket_count(db, raw_bucket: str) -> int:
        row = db.execute("SELECT attempts FROM login_attempts WHERE bucket=?", (_sha256_hex(raw_bucket),)).fetchone()
        return int(row[0]) if row else 0

    @staticmethod
    def _bump_bucket(db, raw_bucket: str, stamp: float) -> None:
        db.execute(
            "INSERT INTO login_attempts VALUES(?,?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1",
            (_sha256_hex(raw_bucket), stamp),
        )

    def _precheck_register(self, db, address: str, stamp: float) -> None:
        db.execute("BEGIN IMMEDIATE")
        self._assert_registration_open(db)
        db.execute("DELETE FROM login_attempts WHERE started_at<?", (stamp - 900,))
        if self._bucket_count(db, "reg_try:" + address) >= REGISTER_TRY_LIMIT:
            raise HTTPException(429, "注册尝试过多，请 15 分钟后重试。")
        if self._bucket_count(db, "reg_ok:" + address) >= REGISTER_OK_LIMIT:
            raise HTTPException(429, "当前网络注册过于频繁，请 15 分钟后重试。")
        self._bump_bucket(db, "reg_try:" + address, stamp)

    def register_user(self, username: str, password: str, address: str):
        stamp = time.time()
        with self.connection() as db:
            self._precheck_register(db, address, stamp)
        cleaned = _validate_username(username)
        valid_password(password)
        encoded = password_hash(password)
        try:
            with self.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                self._assert_registration_open(db)
                if self._bucket_count(db, "reg_ok:" + address) >= REGISTER_OK_LIMIT:
                    raise HTTPException(429, "当前网络注册过于频繁，请 15 分钟后重试。")
                uid = uuid4().hex
                db.execute(
                    "INSERT INTO users(id,username,password_hash,role,disabled,must_change_password,created_at,source) "
                    "VALUES(?,?,?,'member',0,0,?,'self')",
                    (uid, cleaned, encoded, time.time()),
                )
                self._bump_bucket(db, "reg_ok:" + address, stamp)
                row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        except sqlite3.IntegrityError:
            raise HTTPException(409, "该用户名已存在。") from None
        return self.public(row)

    def _enforce_and_record_attempts(self, db, username, address, stamp):
        buckets = [("ip:" + address, 30), ("user:" + username, 10)]
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM login_attempts WHERE started_at<?", (stamp - 900,))
        for raw_bucket, limit in buckets:
            bucket = _sha256_hex(raw_bucket)
            row = db.execute("SELECT attempts FROM login_attempts WHERE bucket=?", (bucket,)).fetchone()
            if row and row[0] >= limit:
                raise HTTPException(429, "登录尝试过多，请 15 分钟后重试。")
        for raw_bucket, _ in buckets:
            bucket = _sha256_hex(raw_bucket)
            db.execute(
                "INSERT INTO login_attempts VALUES(?,?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1",
                (bucket, stamp),
            )

    def authenticate(self, username, password, address):
        stamp = time.time()
        with self.connection() as db:
            self._enforce_and_record_attempts(db, username, address, stamp)
            row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        correct = verify_password(password, row["password_hash"] if row else self.dummy_hash)
        if not correct or not row or row["disabled"]:
            raise HTTPException(401, "用户名或密码不正确。")
        with self.connection() as db:
            db.execute("DELETE FROM login_attempts WHERE bucket=?", (_sha256_hex("user:" + username),))
        return self.public(row)

    def session(self, token):
        if not token or len(token) > 128:
            return None
        with self.connection() as db:
            row = db.execute(
                "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id "
                "WHERE token_hash=? AND expires_at>? AND disabled=0",
                (_sha256_hex(token), time.time()),
            ).fetchone()
        return self.public(row) if row else None

    def revoke(self, token):
        with self.connection() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (_sha256_hex(token),))

    def issue(self, uid):
        token = secrets.token_urlsafe(32)
        with self.connection() as db:
            db.execute("DELETE FROM sessions WHERE expires_at<?", (time.time(),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (_sha256_hex(token), uid, time.time() + SESSION_SECONDS))
        return token

    def users(self):
        with self.connection() as db:
            return [self.public(row) for row in db.execute("SELECT * FROM users ORDER BY created_at")]

    def reserve_cloud(self, uid, limit):
        day = time.strftime("%Y-%m-%d", time.gmtime())
        cutoff = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 31 * 86400))
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("SELECT requests FROM cloud_usage WHERE user_id=? AND day=?", (uid, day)).fetchone()
            if count and count[0] >= limit or limit <= 0:
                raise HTTPException(429, "今天的云端调用次数已用完，可切换至本地模型。")
            db.execute(
                "INSERT INTO cloud_usage VALUES(?,?,1) ON CONFLICT(user_id,day) DO UPDATE SET requests=requests+1",
                (uid, day),
            )
            db.execute("DELETE FROM cloud_usage WHERE day<?", (cutoff,))

    def disable(self, uid, disabled):
        with self.connection() as db:
            row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if not row:
                raise HTTPException(404, "账号不存在。")
            if row["role"] == "admin":
                raise HTTPException(422, "此处仅管理同学账号，不能禁用管理员。")
            db.execute("UPDATE users SET disabled=? WHERE id=?", (int(disabled), uid))
            if disabled:
                db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))

    def change_password(self, uid, old, new):
        valid_password(new)
        with self.connection() as db:
            row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not row or not verify_password(old, row["password_hash"]):
            raise HTTPException(422, "当前密码不正确。")
        if old == new:
            raise HTTPException(422, "新密码需与当前密码不同。")
        encoded = password_hash(new)
        with self.connection() as db:
            db.execute("UPDATE users SET password_hash=?,must_change_password=0 WHERE id=?", (encoded, uid))
            db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
