"""Pure ASGI authentication, CSRF, role, and resource ownership middleware."""
from urllib.parse import urlsplit

from fastapi import Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from .store import MissingConversation

PUBLIC_API_PATHS = {"/api/health", "/api/auth/login", "/api/auth/register", "/api/auth/me"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _deny(code: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=code, headers={"Cache-Control": "no-store"})


def _is_invalid_origin(request: Request) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return False
    try:
        parsed = urlsplit(origin)
        return parsed.netloc != request.headers.get("host") or parsed.scheme != request.url.scheme
    except ValueError:
        return True


def _check_csrf_and_content_type(request: Request, path: str) -> JSONResponse | None:
    if request.method in SAFE_METHODS:
        return None
    if request.headers.get("sec-fetch-site") == "cross-site" or _is_invalid_origin(request):
        return _deny(403, "不允许跨站操作，请从平台页面重试。")
    content_type = request.headers.get("content-type", "").lower()
    exempt = path == "/api/auth/logout" or path.endswith("/stop") or path == "/api/cloud/test"
    if "application/json" not in content_type and not exempt and request.headers.get("content-length", "0") != "0":
        return _deny(415, "请使用 JSON 请求。")
    return None


def _authorize_request(request: Request, path: str, user: dict | None) -> JSONResponse | None:
    if path not in PUBLIC_API_PATHS and not user:
        return _deny(401, "请先登录。")
    if user and user["must_change_password"] and not path.startswith("/api/auth/") and path != "/api/health":
        return _deny(403, "首次登录请先修改密码。")
    admin_only = path.startswith("/api/admin/") or path == "/api/cloud/test" or (path == "/api/cloud" and request.method != "GET")
    if admin_only and (not user or user["role"] != "admin"):
        return _deny(403, "此操作仅限管理员。")
    return None


async def _check_resource_ownership(app, path: str, user: dict | None) -> JSONResponse | None:
    if not user:
        return None
    if path.startswith("/api/conversations/"):
        cid = path.split("/")[3]
        try:
            await run_in_threadpool(app.state.store.get, cid, user["id"])
        except MissingConversation:
            return _deny(404, "这段对话不存在或已经删除。")
    if path.startswith("/api/images/"):
        if not await run_in_threadpool(app.state.store.owns_image, path.split("/")[3], user["id"]):
            return _deny(404, "图片不存在。")
    return None


def _wrap_send(send):
    async def secure_send(message):
        if message["type"] == "http.response.start":
            message["headers"] = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"cache-control"]
            message["headers"].extend([(b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff")])
        await send(message)

    return secure_send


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
        user = await run_in_threadpool(app.state.auth.session, request.cookies.get(app.state.settings.session_cookie))
        scope.setdefault("state", {})["user"] = user

        response = (
            _check_csrf_and_content_type(request, path)
            or _authorize_request(request, path, user)
            or await _check_resource_ownership(app, path, user)
        )
        if response is not None:
            return await response(scope, receive, send)
        await self.app(scope, receive, _wrap_send(send))
