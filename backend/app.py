from contextlib import asynccontextmanager
import re
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx
from pydantic import BaseModel, Field

from .auth import AuthMiddleware, AuthStore, auth_router
from .generation import GenerationManager, sse_event as event
from .media import model_messages, save_image
from .providers import CloudConfig, CloudRegistry
from .runtime import (
    build_cloud_public,
    build_cloud_status,
    probe_cloud_connection,
    probe_local_status,
)
from .settings import ROOT, Settings
from .store import ConversationBusy, MissingConversation, Store


class ChatInput(BaseModel):
    content: str = Field(default="", max_length=20000)
    image: str | None = Field(default=None, max_length=9_000_000)
    max_tokens: int | None = Field(default=None, ge=32, le=16384)


class RenameInput(BaseModel):
    title: str = Field(min_length=1, max_length=80)


class CreateInput(BaseModel):
    provider: Literal["local", "cloud"] = "local"


def create_app(settings: Settings | None = None, transport=None, cloud_transport=None):
    settings = settings or Settings.load()
    image_dir = settings.data_dir / "images"
    cloud = CloudRegistry(settings.data_dir)
    manager = GenerationManager(settings, cloud, image_dir)

    @asynccontextmanager
    async def lifespan(app):
        image_dir.mkdir(parents=True, exist_ok=True)
        app.state.auth = AuthStore(settings.data_dir / "auth.sqlite3")
        app.state.store = Store(settings.data_dir / "app.sqlite3")
        if owner := app.state.auth.first_admin():
            app.state.store.assign_legacy(owner)
        app.state.client = httpx.AsyncClient(base_url=settings.model_url,
            timeout=httpx.Timeout(180, connect=5, pool=5), trust_env=False, transport=transport)
        app.state.cloud_client = httpx.AsyncClient(timeout=httpx.Timeout(180, connect=10, pool=5),
                                                 trust_env=cloud_transport is None, transport=cloud_transport)
        yield
        await manager.cancel_all()
        await app.state.client.aclose()
        await app.state.cloud_client.aclose()

    app = FastAPI(title="Personal Qwen", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.add_middleware(AuthMiddleware)
    app.include_router(auth_router(settings))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return JSONResponse({"detail": [{"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()]}, status_code=422)

    @app.get("/api/cloud")
    def cloud_settings(request: Request):
        return build_cloud_public(cloud, settings, request.state.user)

    @app.put("/api/cloud")
    def save_cloud(body: CloudConfig):
        cloud.save(body)
        return cloud.public()

    @app.post("/api/cloud/test")
    async def test_cloud():
        return await probe_cloud_connection(cloud, app.state.cloud_client)

    @app.exception_handler(MissingConversation)
    async def missing_handler(request, error):
        return JSONResponse({"detail": "这段对话不存在或已经删除。"}, status_code=404)

    @app.exception_handler(ConversationBusy)
    async def busy_handler(request, error):
        return JSONResponse({"detail": "这段对话正在生成，请先停止当前回答。"}, status_code=409)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/status")
    async def status(request: Request, provider: Literal["local", "cloud"] = "local"):
        if provider == "cloud":
            return build_cloud_status(cloud, settings, request.state.user, manager.active_count)
        return await probe_local_status(app.state.client, settings, manager.active_count)

    @app.get("/api/conversations")
    def list_conversations(request: Request):
        return app.state.store.list(request.state.user["id"])

    @app.post("/api/conversations", status_code=201)
    def create_conversation(request: Request, body: CreateInput | None = None):
        provider = body.provider if body else "local"
        config = cloud.load() if provider == "cloud" else None
        if config and not cloud.public()["ready"]:
            raise HTTPException(422, "云端尚未配置完成，请先保存连接并配置密钥。")
        return app.state.store.create(provider, config.route_key if config else None, config.model_id if config else settings.model_id, owner_id=request.state.user["id"])

    @app.get("/api/conversations/{conversation_id}")
    def get_conversation(conversation_id: str):
        return app.state.store.get(conversation_id)

    @app.patch("/api/conversations/{conversation_id}", status_code=204)
    def rename_conversation(conversation_id: str, body: RenameInput):
        title = body.title.strip()
        if not title:
            raise HTTPException(422, "标题不能为空。")
        app.state.store.rename(conversation_id, title)

    @app.delete("/api/conversations/{conversation_id}", status_code=204)
    def delete_conversation(conversation_id: str):
        for name in app.state.store.delete(conversation_id):
            (image_dir / name).unlink(missing_ok=True)

    @app.get("/api/images/{name}")
    def get_image(name: str):
        if not re.fullmatch(r"[a-f0-9]{32}\.png", name) or not (image_dir / name).is_file():
            raise HTTPException(404, "图片不存在。")
        return FileResponse(image_dir / name, media_type="image/png")

    @app.post("/api/conversations/{conversation_id}/stop")
    async def stop(conversation_id: str):
        app.state.store.get(conversation_id)
        await manager.cancel(app, conversation_id)
        return {"status": "stopped"}

    @app.post("/api/conversations/{conversation_id}/messages")
    async def chat(conversation_id: str, body: ChatInput, request: Request):
        return manager.start_stream(app, conversation_id, body, request.state.user)

    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()
