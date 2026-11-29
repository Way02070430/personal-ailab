"""Cookie sessions and administrator-managed accounts; no public registration."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from .store import MissingConversation, Store

COOKIE = "qwen_session"
SESSION_SECONDS = 7 * 24 * 3600
PASSWORD_WORKERS = threading.BoundedSemaphore(2)


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    with PASSWORD_WORKERS:
        value = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768,
                               r=8, p=3, maxmem=64 * 1024 * 1024).hex()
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
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, role TEXT NOT NULL,
                    disabled INTEGER NOT NULL DEFAULT 0,
                    must_change_password INTEGER NOT NULL DEFAULT 1,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS login_attempts (
                    bucket TEXT PRIMARY KEY, started_at REAL NOT NULL, attempts INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cloud_usage (
                    user_id TEXT NOT NULL, day TEXT NOT NULL, requests INTEGER NOT NULL,
                    PRIMARY KEY(user_id, day)
                );
            """)
        os.chmod(path, 0o600)
        self.dummy_hash = password_hash("unused-constant-time-login-check")

    @staticmethod
    def public(row):
        result = {name: row[name] for name in ("id", "username", "role", "disabled", "must_change_password")}
        result.update(disabled=bool(row["disabled"]), must_change_password=bool(row["must_change_password"]))
        return result

    def first_admin(self):
        with self.connection() as db:
            row = db.execute("SELECT id FROM users WHERE role='admin' ORDER BY created_at LIMIT 1").fetchone()
        return row[0] if row else None

    def create_user(self, username, password, role="member", must_change=True):
        username = username.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,31}", username):
            raise HTTPException(422, "用户名需为 3～32 位小写字母、数字、下划线、点或短横线。")
        valid_password(password)
        encoded = password_hash(password)
        try:
            with self.connection() as db:
                uid = uuid4().hex
                db.execute("INSERT INTO users(id,username,password_hash,role,must_change_password,created_at) VALUES(?,?,?,?,?,?)",
                           (uid, username, encoded, role, int(must_change), time.time()))
                row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        except sqlite3.IntegrityError:
            raise HTTPException(409, "该用户名已存在。") from None
        return self.public(row)

    def authenticate(self, username, password, address):
        stamp = time.time()
        buckets = [("ip:" + address, 30), ("user:" + username, 10)]
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM login_attempts WHERE started_at<?", (stamp - 900,))
            for bucket, limit in buckets:
                bucket = hashlib.sha256(bucket.encode()).hexdigest()
                row = db.execute("SELECT attempts FROM login_attempts WHERE bucket=?", (bucket,)).fetchone()
                if row and row[0] >= limit:
                    raise HTTPException(429, "登录尝试过多，请 15 分钟后重试。")
            for bucket, _ in buckets:
                bucket = hashlib.sha256(bucket.encode()).hexdigest()
                db.execute("INSERT INTO login_attempts VALUES(?,?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1", (bucket, stamp))
            row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        correct = verify_password(password, row["password_hash"] if row else self.dummy_hash)
        if not correct or not row or row["disabled"]:
            raise HTTPException(401, "用户名或密码不正确。")
        with self.connection() as db:
            db.execute("DELETE FROM login_attempts WHERE bucket=?", (hashlib.sha256(("user:" + username).encode()).hexdigest(),))
        return self.public(row)

    def session(self, token):
        if not token or len(token) > 128:
            return None
        with self.connection() as db:
            row = db.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE token_hash=? AND expires_at>? AND disabled=0",
                             (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()
        return self.public(row) if row else None

    def revoke(self, token):
        with self.connection() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))

    def issue(self, uid):
        token = secrets.token_urlsafe(32)
        with self.connection() as db:
            db.execute("DELETE FROM sessions WHERE expires_at<?", (time.time(),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), uid, time.time() + SESSION_SECONDS))
        return token

    def users(self):
        with self.connection() as db:
            return [self.public(row) for row in db.execute("SELECT * FROM users ORDER BY created_at")]

    def reserve_cloud(self, uid, limit):
        day = time.strftime("%Y-%m-%d", time.gmtime())
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("SELECT requests FROM cloud_usage WHERE user_id=? AND day=?", (uid, day)).fetchone()
            if count and count[0] >= limit or limit <= 0:
                raise HTTPException(429, "今天的云端调用次数已用完，可切换至本地模型。")
            db.execute("INSERT INTO cloud_usage VALUES(?,?,1) ON CONFLICT(user_id,day) DO UPDATE SET requests=requests+1", (uid, day))
            db.execute("DELETE FROM cloud_usage WHERE day<?", (time.strftime("%Y-%m-%d", time.gmtime(time.time() - 31 * 86400)),))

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


class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)


class AccountInput(LoginInput):
    password: str = Field(min_length=12, max_length=128)


class PasswordInput(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class DisabledInput(BaseModel):
    disabled: bool


def auth_router(settings):
    router = APIRouter(prefix="/api")
    cookie = settings.session_cookie

    @router.get("/auth/me")
    def me(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        return {"user": getattr(request.state, "user", None), "setup_required": request.app.state.auth.first_admin() is None}

    @router.post("/auth/login")
    def login(body: LoginInput, request: Request):
        auth = request.app.state.auth
        user = auth.authenticate(body.username.strip().lower(), body.password, request.client.host if request.client else "unknown")
        auth.revoke(request.cookies.get(cookie, ""))
        token = auth.issue(user["id"])
        response = JSONResponse({"user": user}, headers={"Cache-Control": "no-store"})
        response.set_cookie(cookie, token, max_age=SESSION_SECONDS, httponly=True,
                            secure=settings.secure_cookies, samesite="strict", path="/")
        return response

    @router.post("/auth/logout", status_code=204)
    def logout(request: Request):
        request.app.state.auth.revoke(request.cookies.get(cookie, ""))
        response = Response(status_code=204)
        response.delete_cookie(cookie, secure=settings.secure_cookies, httponly=True, samesite="strict")
        return response

    @router.put("/auth/password", status_code=204)
    def change_password(body: PasswordInput, request: Request):
        request.app.state.auth.change_password(request.state.user["id"], body.current_password, body.new_password)
        if request.state.user["role"] == "admin" and request.state.user["must_change_password"]:
            (settings.data_dir / "admin-initial-password.txt").unlink(missing_ok=True)
        response = Response(status_code=204)
        response.delete_cookie(cookie, secure=settings.secure_cookies, httponly=True, samesite="strict")
        return response

    @router.get("/admin/users")
    def users(request: Request):
        return request.app.state.auth.users()

    @router.post("/admin/users", status_code=201)
    def create_user(body: AccountInput, request: Request):
        return request.app.state.auth.create_user(body.username, body.password)

    @router.patch("/admin/users/{uid}", status_code=204)
    def disable_user(uid: str, body: DisabledInput, request: Request):
        request.app.state.auth.disable(uid, body.disabled)

    return router


class AuthMiddleware:
    """Pure ASGI middleware so SSE disconnect/cancellation behavior is preserved."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        request = Request(scope)
        app = scope["app"]
        path = scope["path"].rstrip("/")
        public = path in {"/api/health", "/api/auth/login", "/api/auth/me"}
        user = await run_in_threadpool(app.state.auth.session, request.cookies.get(app.state.settings.session_cookie))
        scope.setdefault("state", {})["user"] = user

        def deny(code, detail):
            return JSONResponse({"detail": detail}, status_code=code, headers={"Cache-Control": "no-store"})

        response = None
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            try:
                invalid_origin = bool(origin and (urlsplit(origin).netloc != request.headers.get("host") or urlsplit(origin).scheme != request.url.scheme))
            except ValueError:
                invalid_origin = True
            if request.headers.get("sec-fetch-site") == "cross-site" or invalid_origin:
                response = deny(403, "不允许跨站操作，请从平台页面重试。")
            elif "application/json" not in request.headers.get("content-type", "").lower() and path != "/api/auth/logout" and not path.endswith("/stop") and path != "/api/cloud/test":
                # Empty DELETE / POST conversation requests are valid; reject browser simple form submissions.
                if request.headers.get("content-length", "0") != "0":
                    response = deny(415, "请使用 JSON 请求。")
        if response is None and not public and not user:
            response = deny(401, "请先登录。")
        if response is None and user and user["must_change_password"] and not path.startswith("/api/auth/") and path != "/api/health":
            response = deny(403, "首次登录请先修改密码。")
        admin_only = path.startswith("/api/admin/") or path == "/api/cloud/test" or (path == "/api/cloud" and request.method != "GET")
        if response is None and admin_only and (not user or user["role"] != "admin"):
            response = deny(403, "此操作仅限管理员。")
        if response is None and user and path.startswith("/api/conversations/"):
            cid = path.split("/")[3]
            try:
                await run_in_threadpool(app.state.store.get, cid, user["id"])
            except MissingConversation:
                response = deny(404, "这段对话不存在或已经删除。")
        if response is None and user and path.startswith("/api/images/"):
            if not await run_in_threadpool(app.state.store.owns_image, path.split("/")[3], user["id"]):
                response = deny(404, "图片不存在。")
        if response is not None:
            return await response(scope, receive, send)

        async def secure_send(message):
            if message["type"] == "http.response.start":
                message["headers"] = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"cache-control"]
                message["headers"].extend([(b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff")])
            await send(message)
        await self.app(scope, receive, secure_send)
