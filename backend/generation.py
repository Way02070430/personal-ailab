"""Streaming chat generation orchestration, concurrency control, and SSE framing."""
import asyncio
from contextlib import suppress
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import time

import anyio
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
import httpx

from .media import match_vision_capability_reply, model_messages, save_image
from .providers import CloudConfig, CloudRegistry, cloud_error
from .runtime import fetch_local_runtime
from .settings import Settings
from .store import ConversationBusy

logger = logging.getLogger("personal_qwen.generation")


def sse_event(name: str, value: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(value, ensure_ascii=False)}\n\n"


@dataclass
class _PreparedTurn:
    conversation_id: str
    conversation: dict
    user_id: str
    assistant_id: str
    owner_id: str
    content: str
    has_image: bool
    provider: str
    config: CloudConfig | None
    key: str | None
    output_limit: int | None


@dataclass
class _StreamProgress:
    started: float = field(default_factory=time.perf_counter)
    checkpoint: float = field(default_factory=time.perf_counter)
    answer: str = ""
    state: str = "error"
    failure: str | None = None
    timings: dict = field(default_factory=dict)
    usage: dict = field(default_factory=dict)
    finish_reason: str | None = None
    response_source: str = "model"
    first_token: float | None = None


class GenerationManager:
    """Tracks active streams, enforces concurrency/quotas, and handles cancellation."""

    def __init__(self, settings: Settings, cloud: CloudRegistry, image_dir: Path):
        self.settings = settings
        self.cloud = cloud
        self.image_dir = image_dir
        self.active: dict[str, dict] = {}

    @property
    def active_count(self) -> int:
        return len(self.active)

    async def cancel_all(self) -> None:
        tasks = [entry["task"] for entry in list(self.active.values())]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def cancel(self, app, conversation_id: str) -> None:
        entry = self.active.get(conversation_id)
        if not entry:
            return
        entry["task"].cancel()
        with anyio.CancelScope(shield=True):
            with suppress(asyncio.CancelledError):
                await entry["task"]
            app.state.store.interrupt(entry["message_id"])

    def _check_concurrency(self, conversation_id: str, owner_id: str) -> None:
        if conversation_id in self.active:
            raise ConversationBusy()
        if any(entry["owner_id"] == owner_id for entry in self.active.values()):
            raise HTTPException(429, "你已有一条回答正在生成，请先停止或等待完成。")
        if len(self.active) >= self.settings.max_active_requests:
            raise HTTPException(429, "当前生成任务已满，请稍后再试。")

    def _resolve_provider_and_limits(self, existing: dict, body, user: dict):
        provider = existing["provider"]
        config = self.cloud.load() if provider == "cloud" else None
        key = self.cloud.key(config) if config else None
        if config and existing["route_key"] != config.route_key:
            raise HTTPException(409, "云端地址或模型已变更，请新建云端对话后发送。")
        if config and not key:
            raise HTTPException(422, "云端密钥尚未配置，请在本机终端配置。")
        output_limit = (
            body.max_tokens
            if body.max_tokens is not None
            else (config.default_output_tokens if config else self.settings.default_output_tokens)
        )
        maximum = config.max_output_tokens if config else self.settings.max_output_tokens
        if output_limit is not None and maximum is not None and output_limit > maximum:
            raise HTTPException(422, f"所选模型的单次回答上限为 {maximum} tokens。")
        has_history_image = any(message["image"] for message in existing["messages"])
        if config and not config.image_input and (body.image or has_history_image):
            raise HTTPException(422, "此云端模型未配置图片输入能力，请使用文字对话或切换至本地模型。")
        return provider, config, key, output_limit

    def _prepare_turn(self, app, conversation_id: str, body, user: dict) -> _PreparedTurn:
        content = body.content.strip()
        if not content and not body.image:
            raise HTTPException(422, "请输入问题或添加一张图片。")
        existing = app.state.store.get(conversation_id)
        owner_id = user["id"]
        self._check_concurrency(conversation_id, owner_id)
        provider, config, key, output_limit = self._resolve_provider_and_limits(existing, body, user)
        picture = save_image(body.image, self.image_dir) if body.image else None
        try:
            if config and user["role"] != "admin" and self.settings.member_cloud_daily_requests is not None:
                app.state.auth.reserve_cloud(owner_id, self.settings.member_cloud_daily_requests)
            conversation, user_id, assistant_id = app.state.store.prepare(conversation_id, content, picture)
        except Exception:
            if picture:
                (self.image_dir / picture).unlink(missing_ok=True)
            raise
        return _PreparedTurn(
            conversation_id=conversation_id,
            conversation=conversation,
            user_id=user_id,
            assistant_id=assistant_id,
            owner_id=owner_id,
            content=content,
            has_image=bool(body.image),
            provider=provider,
            config=config,
            key=key,
            output_limit=output_limit,
        )

    def _build_upstream_request(self, app, turn: _PreparedTurn, runtime: dict):
        config = turn.config
        payload = {
            "model": config.model_id if config else self.settings.model_id,
            "messages": model_messages(turn.conversation, turn.user_id, self.image_dir, self.settings, runtime),
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if turn.output_limit is not None:
            payload["max_tokens"] = turn.output_limit
        if config and not config.include_usage:
            payload.pop("stream_options")
        if config and config.thinking_mode != "default":
            payload["thinking"] = {"type": config.thinking_mode}
        client = app.state.cloud_client if config else app.state.client
        url = config.base_url + "/chat/completions" if config else "/v1/chat/completions"
        headers = {"Authorization": "Bearer " + turn.key} if config else {}
        return client, url, payload, headers

    async def _raise_upstream_status_error(self, response, turn: _PreparedTurn, runtime: dict) -> None:
        if turn.config:
            await response.aclose()
            raise ValueError(cloud_error(response.status_code))
        details = (await response.aread()).decode(errors="replace")
        if "context" in details.lower() or "exceed" in details.lower():
            raise ValueError(f"输入和回答超出当前 {runtime['context_size']:,} tokens 上下文，请新建对话或缩短问题。")
        raise ValueError(f"模型服务暂时无法处理请求（HTTP {response.status_code}），请稍后重试。")

    async def _consume_sse_lines(
        self, app, response, turn: _PreparedTurn, progress: _StreamProgress, queue: asyncio.Queue
    ) -> None:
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
            progress.timings = chunk.get("timings") or progress.timings
            progress.usage = chunk.get("usage") or progress.usage
            self._process_chunk_choices(app, chunk, turn, progress, queue)
        if not completed and not (turn.config and progress.finish_reason in {"stop", "length", "content_filter"}):
            raise ValueError("模型连接中断，已保留收到的内容。")
        if not progress.answer.strip():
            raise ValueError("模型没有返回正文，请重试。")

    def _process_chunk_choices(
        self, app, chunk: dict, turn: _PreparedTurn, progress: _StreamProgress, queue: asyncio.Queue
    ) -> None:
        for choice in chunk.get("choices") or []:
            progress.finish_reason = choice.get("finish_reason") or progress.finish_reason
            delta = choice.get("delta", {}).get("content")
            if not delta:
                continue
            if progress.first_token is None:
                progress.first_token = (time.perf_counter() - progress.started) * 1000
            progress.answer += delta
            queue.put_nowait(("token", {"delta": delta}))
            if time.perf_counter() - progress.checkpoint > 0.8:
                app.state.store.checkpoint(turn.assistant_id, progress.answer)
                progress.checkpoint = time.perf_counter()

    def _build_metrics(self, turn: _PreparedTurn, progress: _StreamProgress) -> dict:
        config = turn.config
        return {
            "elapsed_ms": (time.perf_counter() - progress.started) * 1000,
            "first_token_ms": progress.first_token,
            "tokens_per_second": progress.timings.get("predicted_per_second"),
            "output_tokens": progress.usage.get("completion_tokens", progress.timings.get("predicted_n")),
            "input_tokens": progress.usage.get("prompt_tokens", progress.timings.get("prompt_n")),
            "finish_reason": progress.finish_reason,
            "response_source": progress.response_source,
            "provider": turn.provider,
            "model_id": config.model_id if config else self.settings.model_id,
            "model_name": config.name if config else "Qwen3.5-9B",
        }

    async def _execute_turn(self, app, turn: _PreparedTurn, progress: _StreamProgress, queue: asyncio.Queue) -> None:
        config = turn.config
        runtime = (
            {"provider": "cloud", "model_id": config.model_id, "vision": config.image_input, "context_size": config.context_size}
            if config
            else await fetch_local_runtime(app.state.client, self.settings)
        )
        # Self-description must come from running service capabilities, not model guesses.
        capability_reply = match_vision_capability_reply(turn.content, turn.has_image, runtime, config)
        if capability_reply is not None:
            progress.response_source = "runtime"
            progress.answer = capability_reply
            progress.first_token = (time.perf_counter() - progress.started) * 1000
            queue.put_nowait(("token", {"delta": capability_reply}))
            progress.state = "completed"
            return
        if turn.has_image and not runtime["vision"]:
            raise ValueError("当前推理服务未启用视觉能力，请检查视觉投影器是否已加载。")
        client, url, payload, headers = self._build_upstream_request(app, turn, runtime)
        async with client.stream("POST", url, json=payload, headers=headers) as response:
            if response.status_code != 200:
                await self._raise_upstream_status_error(response, turn, runtime)
            await self._consume_sse_lines(app, response, turn, progress, queue)
        progress.state = "completed"

    async def _run_generation(self, app, turn: _PreparedTurn, queue: asyncio.Queue) -> None:
        progress = _StreamProgress()
        try:
            await self._execute_turn(app, turn, progress, queue)
        except asyncio.CancelledError:
            progress.state = "stopped"
        except httpx.HTTPError as error:
            logger.warning("Upstream connection failed (provider=%s): %s", turn.provider, type(error).__name__)
            progress.failure = (
                "无法连接云端模型，请检查网络、地址和代理配置。"
                if turn.config
                else "无法连接本地模型，请确认 Qwen3.5-9B 服务正在运行。"
            )
        except (ValueError, OSError) as error:
            progress.failure = str(error)[:240]
        except Exception:
            logger.exception("Unexpected generation failure for conversation=%s", turn.conversation_id)
            progress.failure = "生成过程中出现异常，已保存收到的内容。"
        finally:
            metrics = self._build_metrics(turn, progress)
            message = app.state.store.finish(turn.assistant_id, progress.answer, progress.state, progress.failure, metrics)
            queue.put_nowait(("error" if progress.failure else "done", {"message": message, "detail": progress.failure}))
            self.active.pop(turn.conversation_id, None)

    def _attach_cancel_recovery(self, app, task: asyncio.Task, turn: _PreparedTurn, queue: asyncio.Queue) -> None:
        def recover_cancelled_task(finished):
            # Cancellation can arrive before the coroutine enters its try/finally.
            if finished.cancelled():
                message = app.state.store.finish(turn.assistant_id, "", "stopped")
                queue.put_nowait(("done", {"message": message, "detail": None}))
                if self.active.get(turn.conversation_id, {}).get("task") is finished:
                    self.active.pop(turn.conversation_id, None)

        task.add_done_callback(recover_cancelled_task)

    def start_stream(self, app, conversation_id: str, body, user: dict) -> StreamingResponse:
        turn = self._prepare_turn(app, conversation_id, body, user)
        queue: asyncio.Queue = asyncio.Queue()
        task = asyncio.create_task(self._run_generation(app, turn, queue))
        self.active[conversation_id] = {"task": task, "message_id": turn.assistant_id, "owner_id": turn.owner_id}
        self._attach_cancel_recovery(app, task, turn, queue)

        async def stream():
            try:
                yield sse_event("meta", {"conversation": turn.conversation, "user_id": turn.user_id, "assistant_id": turn.assistant_id})
                while True:
                    name, value = await queue.get()
                    yield sse_event(name, value)
                    if name in {"done", "error"}:
                        break
            finally:
                if not task.done():
                    await self.cancel(app, conversation_id)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
