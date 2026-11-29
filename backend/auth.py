"""Cookie sessions and administrator-managed accounts; no public registration."""
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse

from .auth_middleware import AuthMiddleware
from .auth_store import (
    AuthStore,
    COOKIE,
    PASSWORD_WORKERS,
    SESSION_SECONDS,
    password_hash,
    valid_password,
    verify_password,
)

__all__ = [
    "AccountInput",
    "AuthMiddleware",
    "AuthStore",
    "COOKIE",
    "DisabledInput",
    "LoginInput",
    "PASSWORD_WORKERS",
    "PasswordInput",
    "SESSION_SECONDS",
    "auth_router",
    "password_hash",
    "valid_password",
    "verify_password",
]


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


def _clear_session_cookie(response: Response, settings) -> Response:
    response.delete_cookie(
        settings.session_cookie,
        secure=settings.secure_cookies,
        httponly=True,
        samesite="strict",
    )
    return response


def _handle_me(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {
        "user": getattr(request.state, "user", None),
        "setup_required": request.app.state.auth.first_admin() is None,
    }


def _handle_login(body: LoginInput, request: Request, settings):
    cookie = settings.session_cookie
    auth = request.app.state.auth
    client_host = request.client.host if request.client else "unknown"
    user = auth.authenticate(body.username.strip().lower(), body.password, client_host)
    auth.revoke(request.cookies.get(cookie, ""))
    token = auth.issue(user["id"])
    response = JSONResponse({"user": user}, headers={"Cache-Control": "no-store"})
    response.set_cookie(
        cookie,
        token,
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
        path="/",
    )
    return response


def _handle_logout(request: Request, settings):
    request.app.state.auth.revoke(request.cookies.get(settings.session_cookie, ""))
    return _clear_session_cookie(Response(status_code=204), settings)


def _handle_change_password(body: PasswordInput, request: Request, settings):
    user = request.state.user
    request.app.state.auth.change_password(user["id"], body.current_password, body.new_password)
    if user["role"] == "admin" and user["must_change_password"]:
        (settings.data_dir / "admin-initial-password.txt").unlink(missing_ok=True)
    return _clear_session_cookie(Response(status_code=204), settings)


def _register_admin_routes(router: APIRouter):
    @router.get("/admin/users")
    def users(request: Request):
        return request.app.state.auth.users()

    @router.post("/admin/users", status_code=201)
    def create_user(body: AccountInput, request: Request):
        return request.app.state.auth.create_user(body.username, body.password)

    @router.patch("/admin/users/{uid}", status_code=204)
    def disable_user(uid: str, body: DisabledInput, request: Request):
        request.app.state.auth.disable(uid, body.disabled)


def auth_router(settings):
    router = APIRouter(prefix="/api")

    @router.get("/auth/me")
    def me(request: Request, response: Response):
        return _handle_me(request, response)

    @router.post("/auth/login")
    def login(body: LoginInput, request: Request):
        return _handle_login(body, request, settings)

    @router.post("/auth/logout", status_code=204)
    def logout(request: Request):
        return _handle_logout(request, settings)

    @router.put("/auth/password", status_code=204)
    def change_password(body: PasswordInput, request: Request):
        return _handle_change_password(body, request, settings)

    _register_admin_routes(router)
    return router
