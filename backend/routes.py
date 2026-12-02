"""FastAPI business HTTP routes for health, status, cloud config, conversations, and images."""
from pathlib import Path
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .generation import GenerationManager
from .providers import CloudConfig, CloudRegistry
from .runtime import (
    build_cloud_public,
    build_cloud_status,
    probe_cloud_connection,
    probe_local_status,
)
from .settings import Settings


class ChatInput(BaseModel):
    content: str = Field(default="", max_length=20000)
    image: str | None = Field(default=None, max_length=9_000_000)
    max_tokens: int | None = Field(default=None, ge=32, le=2000000)


class RenameInput(BaseModel):
    title: str = Field(min_length=1, max_length=80)


class CreateInput(BaseModel):
    provider: Literal["local", "cloud"] = "local"


def _register_status_and_cloud_routes(
    router: APIRouter, settings: Settings, cloud: CloudRegistry, manager: GenerationManager
) -> None:
    @router.get("/health")
    def health():
        return {"status": "ok"}

    @router.get("/status")
    async def status(request: Request, provider: Literal["local", "cloud"] = "local"):
        if provider == "cloud":
            return build_cloud_status(cloud, settings, request.state.user, manager.active_count)
        return await probe_local_status(request.app.state.client, settings, manager.active_count)

    @router.get("/cloud")
    def cloud_settings(request: Request):
        return build_cloud_public(cloud, settings, request.state.user)

    @router.put("/cloud")
    def save_cloud(body: CloudConfig):
        cloud.save(body)
        return cloud.public()

    @router.post("/cloud/test")
    async def test_cloud(request: Request):
        return await probe_cloud_connection(cloud, request.app.state.cloud_client)


def _register_conversation_routes(
    router: APIRouter, settings: Settings, cloud: CloudRegistry, manager: GenerationManager, image_dir: Path
) -> None:
    @router.get("/conversations")
    def list_conversations(request: Request):
        return request.app.state.store.list(request.state.user["id"])

    @router.post("/conversations", status_code=201)
    def create_conversation(request: Request, body: CreateInput | None = None):
        provider = body.provider if body else "local"
        config = cloud.load() if provider == "cloud" else None
        if config and not cloud.public()["ready"]:
            raise HTTPException(422, "云端尚未配置完成，请先保存连接并配置密钥。")
        route_key = config.route_key if config else None
        model_id = config.model_id if config else settings.model_id
        return request.app.state.store.create(provider, route_key, model_id, owner_id=request.state.user["id"])

    @router.get("/conversations/{conversation_id}")
    def get_conversation(conversation_id: str, request: Request):
        return request.app.state.store.get(conversation_id)

    @router.patch("/conversations/{conversation_id}", status_code=204)
    def rename_conversation(conversation_id: str, body: RenameInput, request: Request):
        title = body.title.strip()
        if not title:
            raise HTTPException(422, "标题不能为空。")
        request.app.state.store.rename(conversation_id, title)

    @router.delete("/conversations/{conversation_id}", status_code=204)
    def delete_conversation(conversation_id: str, request: Request):
        for name in request.app.state.store.delete(conversation_id):
            (image_dir / name).unlink(missing_ok=True)


def _register_media_and_generation_routes(
    router: APIRouter, manager: GenerationManager, image_dir: Path
) -> None:
    @router.get("/images/{name}")
    def get_image(name: str):
        if not re.fullmatch(r"[a-f0-9]{32}\.png", name) or not (image_dir / name).is_file():
            raise HTTPException(404, "图片不存在。")
        return FileResponse(image_dir / name, media_type="image/png")

    @router.post("/conversations/{conversation_id}/stop")
    async def stop(conversation_id: str, request: Request):
        request.app.state.store.get(conversation_id)
        await manager.cancel(request.app, conversation_id)
        return {"status": "stopped"}

    @router.post("/conversations/{conversation_id}/messages")
    async def chat(conversation_id: str, body: ChatInput, request: Request):
        return manager.start_stream(request.app, conversation_id, body, request.state.user)


def create_api_router(
    settings: Settings, cloud: CloudRegistry, manager: GenerationManager, image_dir: Path
) -> APIRouter:
    router = APIRouter(prefix="/api")
    _register_status_and_cloud_routes(router, settings, cloud, manager)
    _register_conversation_routes(router, settings, cloud, manager, image_dir)
    _register_media_and_generation_routes(router, manager, image_dir)
    return router
