"""FastAPI application factory and ASGI entrypoint."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx

from .auth import AuthMiddleware, AuthStore, auth_router
from .generation import GenerationManager, sse_event as event
from .media import model_messages, save_image
from .providers import CloudRegistry
from .routes import ChatInput, CreateInput, RenameInput, create_api_router
from .settings import ROOT, Settings
from .store import ConversationBusy, MissingConversation, Store

__all__ = [
    "ChatInput",
    "CreateInput",
    "RenameInput",
    "app",
    "create_app",
    "event",
    "model_messages",
    "save_image",
]


def _create_lifespan(settings: Settings, image_dir: Path, manager: GenerationManager, transport, cloud_transport):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        image_dir.mkdir(parents=True, exist_ok=True)
        app.state.auth = AuthStore(settings.data_dir / "auth.sqlite3")
        app.state.store = Store(settings.data_dir / "app.sqlite3")
        if owner := app.state.auth.first_admin():
            app.state.store.assign_legacy(owner)
        app.state.client = httpx.AsyncClient(
            base_url=settings.model_url,
            timeout=httpx.Timeout(180, connect=5, pool=5),
            trust_env=False,
            transport=transport,
        )
        app.state.cloud_client = httpx.AsyncClient(
            timeout=httpx.Timeout(180, connect=10, pool=5),
            trust_env=cloud_transport is None,
            transport=cloud_transport,
        )
        yield
        await manager.cancel_all()
        await app.state.client.aclose()
        await app.state.cloud_client.aclose()

    return lifespan


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        items = [{"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()]
        return JSONResponse({"detail": items}, status_code=422)

    @app.exception_handler(MissingConversation)
    async def missing_handler(request, error):
        return JSONResponse({"detail": "这段对话不存在或已经删除。"}, status_code=404)

    @app.exception_handler(ConversationBusy)
    async def busy_handler(request, error):
        return JSONResponse({"detail": "这段对话正在生成，请先停止当前回答。"}, status_code=409)


def create_app(settings: Settings | None = None, transport=None, cloud_transport=None) -> FastAPI:
    settings = settings or Settings.load()
    image_dir = settings.data_dir / "images"
    cloud = CloudRegistry(settings.data_dir)
    manager = GenerationManager(settings, cloud, image_dir)

    app = FastAPI(
        title="Personal Qwen",
        lifespan=_create_lifespan(settings, image_dir, manager, transport, cloud_transport),
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.add_middleware(AuthMiddleware)
    _register_exception_handlers(app)
    app.include_router(auth_router(settings))
    app.include_router(create_api_router(settings, cloud, manager, image_dir))

    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()
