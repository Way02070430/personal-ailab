import asyncio
import base64
from contextlib import asynccontextmanager, suppress
import io
import json
from pathlib import Path
import re
import time
from uuid import uuid4
from typing import Literal

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import httpx
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from .settings import ROOT, Settings
from .providers import CloudConfig, CloudRegistry, cloud_error
from .store import ConversationBusy, MissingConversation, Store
from .auth import AuthMiddleware, AuthStore, auth_router

Image.MAX_IMAGE_PIXELS = 20_000_000


class ChatInput(BaseModel):
    content: str = Field(default="", max_length=20000)
    image: str | None = Field(default=None, max_length=9_000_000)
    max_tokens: int | None = Field(default=None, ge=32, le=16384)


class RenameInput(BaseModel):
    title: str = Field(min_length=1, max_length=80)


class CreateInput(BaseModel):
    provider: Literal["local", "cloud"] = "local"


def save_image(data_uri: str, directory: Path):
    prefix, separator, encoded = data_uri.partition(",")
    if not separator or prefix not in {"data:image/png;base64", "data:image/jpeg;base64", "data:image/webp;base64"}:
        raise HTTPException(422, "请上传 PNG、JPEG 或 WebP 图片。")
    try:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > 6 * 1024 * 1024:
            raise HTTPException(422, "图片请控制在 6MB 以内。")
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in {"PNG", "JPEG", "WEBP"}:
                raise ValueError("Unsupported image")
            if source.width * source.height > 20_000_000:
                raise ValueError("Image dimensions exceed limit")
            source.load()
            image = source.convert("RGB")
            image.thumbnail((2048, 2048))
            name = uuid4().hex + ".png"
            image.save(directory / name, format="PNG")
            return name
    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "无法读取图片，请换一张有效的 PNG、JPEG 或 WebP 图片。") from error


def model_messages(conversation, user_id, image_dir, settings, runtime):
    vision_description = (
        "本服务已确认启用视觉能力，支持文字和用户实际上传的图片。"
        "用户可点击输入框旁的图片按钮，上传 PNG、JPEG 或 WebP 后提问。"
        "你可以分析收到的图片，不要误称自己是纯文本模型或无法识图。"
        if runtime["vision"] else "本服务当前未确认视觉能力可用，不要声称已经看到图片。"
    )
    if runtime.get("provider") == "cloud":
        vision_description = ("用户将此云端模型配置为支持图片，请根据实际收到的图片分析。" if runtime["vision"]
                              else "此云端模型尚未配置图片输入能力，不要声称已经看到图片。")
    deployment = (
        "你是一个技术学习助手。请用中文清楚地回答，必要时给出代码和步骤；不确定时说明原因。\n"
        f"当前平台的部署信息：模型 {runtime.get('model_id', settings.model_id)}，"
        + ("通过用户配置的云端 API 调用，能力与上下文数值来自用户配置，" if runtime.get("provider") == "cloud" else "本地 Q4_K_M 量化，") +
        f"上下文总窗口为 {runtime['context_size']} tokens，包含系统提示、历史、当前输入和输出。\n"
        f"{vision_description}"
        "如果用户未附图片，请邀请其上传；不要编造未收到的图片内容。"
        "关于当前能力和上下文大小，以上部署信息优先于历史回答中可能出现的错误自述。"
        "数学公式请使用 LaTeX：行内用 $...$，独立公式用 $$...$$；不要将公式放入代码块。"
    )
    result = [{"role": "system", "content": deployment}]
    messages = conversation["messages"]
    assistants = {message["request_id"]: message for message in messages if message["role"] == "assistant"}
    for message in messages:
        if message["role"] != "user":
            continue
        assistant = assistants.get(message["request_id"])
        if message["id"] != user_id and not (assistant and assistant["status"] in {"completed", "stopped"} and assistant["content"]):
            continue
        content = message["content"]
        if message["image"]:
            image = base64.b64encode((image_dir / message["image"]).read_bytes()).decode()
            content = [{"type": "text", "text": content or "请描述这张图片。"},
                       {"type": "image_url", "image_url": {"url": "data:image/png;base64," + image}}]
        result.append({"role": "user", "content": content})
        if message["id"] != user_id:
            result.append({"role": "assistant", "content": assistant["content"]})
    return result


def event(name, value):
    return f"event: {name}\ndata: {json.dumps(value, ensure_ascii=False)}\n\n"


def create_app(settings: Settings | None = None, transport=None, cloud_transport=None):
    settings = settings or Settings.load()
    active = {}
    image_dir = settings.data_dir / "images"
    cloud = CloudRegistry(settings.data_dir)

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
        tasks = [entry["task"] for entry in list(active.values())]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await app.state.client.aclose()
        await app.state.cloud_client.aclose()

    app = FastAPI(title="Personal Qwen", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.add_middleware(AuthMiddleware)
    app.include_router(auth_router(settings))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return JSONResponse({"detail": [{"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()]}, status_code=422)

    def cloud_public(request):
        result = cloud.public()
        if request.state.user["role"] == "admin":
            result["credential_command"] = ("docker compose -f /opt/personal-qwen/app/deploy/compose.yaml exec platform python scripts/configure-cloud-key.py" if settings.deployment == "ecs" else "wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/configure-cloud-key.py")
            result["credential_location"] = "云服务器终端" if settings.deployment == "ecs" else "本机 PowerShell"
        if request.state.user["role"] != "admin":
            result["max_output_tokens"] = min(result["max_output_tokens"], 2048)
            result["default_output_tokens"] = min(result["default_output_tokens"], result["max_output_tokens"])
        return result

    async def runtime_info():
        response = await app.state.client.get("/props", timeout=5)
        response.raise_for_status()
        properties = response.json()
        return {"vision": properties.get("modalities", {}).get("vision") is True,
                "context_size": properties.get("default_generation_settings", {}).get("n_ctx", settings.context_size),
                "provider": "local", "model_id": settings.model_id}

    @app.get("/api/cloud")
    def cloud_settings(request: Request):
        return cloud_public(request)

    @app.put("/api/cloud")
    def save_cloud(body: CloudConfig):
        cloud.save(body)
        return cloud.public()

    @app.post("/api/cloud/test")
    async def test_cloud():
        config = cloud.load()
        key = cloud.key(config)
        if not config.base_url or not config.model_id or not key:
            raise HTTPException(422, "请先保存云端地址、模型，并在本机终端配置密钥。")
        try:
            response = await app.state.cloud_client.get(config.base_url + "/models", headers={"Authorization": "Bearer " + key}, timeout=10)
            if response.status_code != 200:
                message = cloud_error(response.status_code)
                if response.status_code in {404, 405}:
                    message = "该服务未提供模型列表接口，尚无法验证；可按服务商文档检查配置后尝试聊天。"
                cloud.record_check(config, key, False, message)
            else:
                found = config.model_id in [model.get("id") for model in response.json().get("data", [])]
                cloud.record_check(config, key, found, "连接成功，模型列表中已找到所选模型；尚未发送聊天请求。" if found else "连接成功，但模型列表中没有该模型，请核对名称和权限。")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            cloud.record_check(config, key, False, "无法验证云端连接，请检查地址、网络、代理和服务响应格式。")
        return cloud.public()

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
            config = cloud_public(request)
            return {**config, "online": bool(config["connection"] and config["connection"]["ok"]),
                    "quantization": "服务商管理", "mode": "云端 API", "active_requests": len(active)}
        online = False
        runtime = {"vision": False, "context_size": settings.context_size}
        try:
            health = await app.state.client.get("/health", timeout=2)
            models = await app.state.client.get("/v1/models", timeout=2)
            online = health.status_code == 200 and models.status_code == 200 and settings.model_id in [item["id"] for item in models.json()["data"]]
            if online:
                runtime = await runtime_info()
        except (httpx.HTTPError, KeyError, ValueError):
            pass
        return {"online": online, "name": "Qwen3.5-9B", "model_id": settings.model_id,
                "quantization": "Q4_K_M", "context_size": runtime["context_size"],
                "image_input": online and runtime["vision"], "mode": "标准模式", "active_requests": len(active),
                "default_output_tokens": settings.default_output_tokens, "max_output_tokens": settings.max_output_tokens,
                "provider": "local", "ready": online}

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

    async def cancel_generation(conversation_id):
        entry = active.get(conversation_id)
        if entry:
            entry["task"].cancel()
            with anyio.CancelScope(shield=True):
                with suppress(asyncio.CancelledError):
                    await entry["task"]
                app.state.store.interrupt(entry["message_id"])

    @app.post("/api/conversations/{conversation_id}/stop")
    async def stop(conversation_id: str):
        app.state.store.get(conversation_id)
        await cancel_generation(conversation_id)
        return {"status": "stopped"}

    @app.post("/api/conversations/{conversation_id}/messages")
    async def chat(conversation_id: str, body: ChatInput, request: Request):
        content = body.content.strip()
        if not content and not body.image:
            raise HTTPException(422, "请输入问题或添加一张图片。")
        existing = app.state.store.get(conversation_id)
        owner_id = request.state.user["id"]
        if conversation_id in active:
            raise ConversationBusy()
        if any(entry["owner_id"] == owner_id for entry in active.values()):
            raise HTTPException(429, "你已有一条回答正在生成，请先停止或等待完成。")
        if len(active) >= settings.max_active_requests:
            raise HTTPException(429, "当前生成任务已满，请稍后再试。")
        provider = existing["provider"]
        config = cloud.load() if provider == "cloud" else None
        key = cloud.key(config) if config else None
        if config and existing["route_key"] != config.route_key:
            raise HTTPException(409, "云端地址或模型已变更，请新建云端对话后发送。")
        if config and not key:
            raise HTTPException(422, "云端密钥尚未配置，请在本机终端配置。")
        output_limit = body.max_tokens or (config.default_output_tokens if config else settings.default_output_tokens)
        maximum = config.max_output_tokens if config else settings.max_output_tokens
        if config and request.state.user["role"] != "admin":
            maximum = min(maximum, 2048)
            if body.max_tokens is None:
                output_limit = min(output_limit, maximum)
        if output_limit > maximum:
            raise HTTPException(422, f"所选模型的单次回答上限为 {maximum} tokens。")
        if config and not config.image_input and (body.image or any(message["image"] for message in existing["messages"])):
            raise HTTPException(422, "此云端模型未配置图片输入能力，请使用文字对话或切换至本地模型。")
        picture = save_image(body.image, image_dir) if body.image else None
        try:
            if config and request.state.user["role"] != "admin":
                app.state.auth.reserve_cloud(owner_id, settings.member_cloud_daily_requests)
            conversation, user_id, assistant_id = app.state.store.prepare(conversation_id, content, picture)
        except Exception:
            if picture:
                (image_dir / picture).unlink(missing_ok=True)
            raise
        queue = asyncio.Queue()

        async def run_generation():
            answer, state, failure = "", "error", None
            timings, usage = {}, {}
            finish_reason = None
            response_source = "model"
            started, checkpoint, first_token = time.perf_counter(), time.perf_counter(), None
            try:
                runtime = ({"provider": "cloud", "model_id": config.model_id, "vision": config.image_input, "context_size": config.context_size}
                           if config else await runtime_info())
                # Self-description must come from running service capabilities, not model guesses.
                capability_question = re.fullmatch(
                    r"(?:你|您)(?:现在|目前|当前|到底|真的)?(?:可以|能|会|支持|能不能|会不会|不能|能否|可否|是否能|是否可以|是否支持|可不可以|支持不支持)?"
                    r"(?:直接)?(?:识图|看图|(?:识别|看懂|理解|分析|查看)(?:我(?:上传|发)的)?图片)(?:吗|么|不|吗还是不能)?[？?。！!\s]*",
                    content)
                if capability_question and not body.image:
                    response_source = "runtime"
                    answer = ("可以。当前推理服务已确认启用视觉能力。请点击输入框旁的图片按钮上传 PNG、JPEG 或 WebP 图片，再提出问题；我会根据实际收到的图片分析。"
                              if runtime["vision"] else "当前推理服务未启用视觉能力，暂时无法分析图片。请检查视觉投影器是否已加载。")
                    if config:
                        answer = ("当前云端模型被配置为支持图片输入，可上传图片后实际验证。" if config.image_input else "当前云端模型未配置图片输入能力。可切换至本地模型分析图片。")
                    first_token = (time.perf_counter() - started) * 1000
                    queue.put_nowait(("token", {"delta": answer}))
                    state = "completed"
                    return
                if body.image and not runtime["vision"]:
                    raise ValueError("当前推理服务未启用视觉能力，请检查视觉投影器是否已加载。")
                payload = {"model": config.model_id if config else settings.model_id, "messages": model_messages(conversation, user_id, image_dir, settings, runtime),
                           "max_tokens": output_limit, "stream": True, "stream_options": {"include_usage": True}}
                if config and not config.include_usage:
                    payload.pop("stream_options")
                if config and config.thinking_mode != "default":
                    payload["thinking"] = {"type": config.thinking_mode}
                request_client = app.state.cloud_client if config else app.state.client
                request_url = config.base_url + "/chat/completions" if config else "/v1/chat/completions"
                headers = {"Authorization": "Bearer " + key} if config else {}
                async with request_client.stream("POST", request_url, json=payload, headers=headers) as response:
                    if response.status_code != 200:
                        if config:
                            await response.aclose()
                            raise ValueError(cloud_error(response.status_code))
                        details = (await response.aread()).decode(errors="replace")
                        if "context" in details.lower() or "exceed" in details.lower():
                            raise ValueError(f"输入和回答超出当前 {runtime['context_size']:,} tokens 上下文，请新建对话或缩短问题。")
                        raise ValueError(f"模型服务暂时无法处理请求（HTTP {response.status_code}），请稍后重试。")
                    completed = False
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw:
                            continue
                        if raw == "[DONE]":
                            completed = True
                            break
                        chunk = json.loads(raw)
                        if chunk.get("error"):
                            raise ValueError("模型生成失败，请缩短问题后重试。")
                        timings = chunk.get("timings") or timings
                        usage = chunk.get("usage") or usage
                        for choice in chunk.get("choices") or []:
                            finish_reason = choice.get("finish_reason") or finish_reason
                            delta = choice.get("delta", {}).get("content")
                            if delta:
                                if first_token is None:
                                    first_token = (time.perf_counter() - started) * 1000
                                answer += delta
                                queue.put_nowait(("token", {"delta": delta}))
                                if time.perf_counter() - checkpoint > 0.8:
                                    app.state.store.checkpoint(assistant_id, answer)
                                    checkpoint = time.perf_counter()
                    if not completed and not (config and finish_reason in {"stop", "length", "content_filter"}):
                        raise ValueError("模型连接中断，已保留收到的内容。")
                    if not answer.strip():
                        raise ValueError("模型没有返回正文，请重试。")
                    state = "completed"
            except asyncio.CancelledError:
                state = "stopped"
            except httpx.HTTPError:
                failure = "无法连接云端模型，请检查网络、地址和代理配置。" if config else "无法连接本地模型，请确认 Qwen3.5-9B 服务正在运行。"
            except (ValueError, OSError) as error:
                failure = str(error)[:240]
            except Exception:
                failure = "生成过程中出现异常，已保存收到的内容。"
            finally:
                metrics = {"elapsed_ms": (time.perf_counter() - started) * 1000,
                           "first_token_ms": first_token, "tokens_per_second": timings.get("predicted_per_second"),
                           "output_tokens": usage.get("completion_tokens", timings.get("predicted_n")),
                           "input_tokens": usage.get("prompt_tokens", timings.get("prompt_n"))}
                metrics["finish_reason"] = finish_reason
                metrics["response_source"] = response_source
                metrics.update(provider=provider, model_id=config.model_id if config else settings.model_id,
                               model_name=config.name if config else "Qwen3.5-9B")
                message = app.state.store.finish(assistant_id, answer, state, failure, metrics)
                queue.put_nowait(("error" if failure else "done", {"message": message, "detail": failure}))
                active.pop(conversation_id, None)

        task = asyncio.create_task(run_generation())
        active[conversation_id] = {"task": task, "message_id": assistant_id, "owner_id": owner_id}

        def recover_cancelled_task(finished):
            # Cancellation can arrive before the coroutine enters its try/finally.
            if finished.cancelled():
                message = app.state.store.finish(assistant_id, "", "stopped")
                queue.put_nowait(("done", {"message": message, "detail": None}))
                if active.get(conversation_id, {}).get("task") is finished:
                    active.pop(conversation_id, None)

        task.add_done_callback(recover_cancelled_task)

        async def stream():
            try:
                yield event("meta", {"conversation": conversation, "user_id": user_id, "assistant_id": assistant_id})
                while True:
                    name, value = await queue.get()
                    yield event(name, value)
                    if name in {"done", "error"}:
                        break
            finally:
                if not task.done():
                    await cancel_generation(conversation_id)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()
