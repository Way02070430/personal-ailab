"""Cookie sessions, administrator-managed accounts, and quota-limited self-registration."""
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse

from .auth_middleware import AuthMiddleware
from .auth_store import (
    AuthStore,
    COOKIE,
    MAX_REGISTRATION_QUOTA,
    PASSWORD_WORKERS,
    SESSION_SECONDS,
    password_hash,
    valid_password,
    verify_password,
)

LOOPBACK_HOSTS = {"127.0.0.1", "::1"}

__all__ = [
    "AccountInput",
    "AuthMiddleware",
    "AuthStore",
    "COOKIE",
    "DisabledInput",
    "LoginInput",
    "PASSWORD_WORKERS",
    "PasswordInput",
    "RegistrationConfigInput",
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


class RegistrationConfigInput(BaseModel):
    enabled: bool
    quota: int = Field(ge=0, le=MAX_REGISTRATION_QUOTA)


def _client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if peer in LOOPBACK_HOSTS:
        forwarded = request.headers.get("x-forwarded-for", "")
        hops = [part.strip() for part in forwarded.split(",") if part.strip()]
        if hops:
            return hops[-1]
    return peer


def _clear_session_cookie(response: Response, settings) -> Response:
    response.delete_cookie(
        settings.session_cookie,
        secure=settings.secure_cookies,
        httponly=True,
        samesite="strict",
    )
    return response


def _issue_session_response(user: dict, request: Request, settings, status_code: int = 200) -> JSONResponse:
    cookie = settings.session_cookie
    auth = request.app.state.auth
    auth.revoke(request.cookies.get(cookie, ""))
    token = auth.issue(user["id"])
    response = JSONResponse({"user": user}, status_code=status_code, headers={"Cache-Control": "no-store"})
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


def _handle_me(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    auth = request.app.state.auth
    return {
        "user": getattr(request.state, "user", None),
        "setup_required": auth.first_admin() is None,
        "registration_open": auth.registration_status()["open"],
    }


def _handle_login(body: LoginInput, request: Request, settings):
    auth = request.app.state.auth
    user = auth.authenticate(body.username.strip().lower(), body.password, _client_ip(request))
    return _issue_session_response(user, request, settings, status_code=200)


def _handle_register(body: AccountInput, request: Request, settings):
    auth = request.app.state.auth
    user = auth.register_user(body.username, body.password, _client_ip(request))
    return _issue_session_response(user, request, settings, status_code=201)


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

    @router.get("/admin/registration")
    def get_registration(request: Request):
        return request.app.state.auth.registration_status()

    @router.put("/admin/registration")
    def update_registration(body: RegistrationConfigInput, request: Request):
        return request.app.state.auth.update_registration(body.enabled, body.quota)


def auth_router(settings):
    router = APIRouter(prefix="/api")

    @router.get("/auth/me")
    def me(request: Request, response: Response):
        return _handle_me(request, response)

    @router.post("/auth/login")
    def login(body: LoginInput, request: Request):
        return _handle_login(body, request, settings)

    @router.post("/auth/register", status_code=201)
    def register(body: AccountInput, request: Request):
        return _handle_register(body, request, settings)

    @router.post("/auth/logout", status_code=204)
    def logout(request: Request):
        return _handle_logout(request, settings)

    @router.put("/auth/password", status_code=204)
    def change_password(body: PasswordInput, request: Request):
        return _handle_change_password(body, request, settings)

    _register_admin_routes(router)
    return router
