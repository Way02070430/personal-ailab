"""Local inference engine and cloud API runtime probing helpers."""
import logging

from fastapi import HTTPException
import httpx

from .providers import CloudRegistry, cloud_error
from .settings import Settings

logger = logging.getLogger("personal_qwen.runtime")

ECS_CREDENTIAL_CMD = (
    "docker compose -f /opt/personal-qwen/app/deploy/compose.yaml "
    "exec platform python scripts/configure-cloud-key.py"
)
LOCAL_CREDENTIAL_CMD = (
    "wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python "
    "/mnt/d/code/personal-qwen/scripts/configure-cloud-key.py"
)


def build_cloud_public(cloud: CloudRegistry, settings: Settings, user: dict) -> dict:
    result = cloud.public()
    if user["role"] == "admin":
        is_ecs = settings.deployment == "ecs"
        result["credential_command"] = ECS_CREDENTIAL_CMD if is_ecs else LOCAL_CREDENTIAL_CMD
        result["credential_location"] = "云服务器终端" if is_ecs else "本机 PowerShell"
    else:
        result["max_output_tokens"] = min(result["max_output_tokens"], 2048)
        result["default_output_tokens"] = min(result["default_output_tokens"], result["max_output_tokens"])
    return result


def build_cloud_status(cloud: CloudRegistry, settings: Settings, user: dict, active_count: int) -> dict:
    config = build_cloud_public(cloud, settings, user)
    return {
        **config,
        "online": bool(config["connection"] and config["connection"]["ok"]),
        "quantization": "服务商管理",
        "mode": "云端 API",
        "active_requests": active_count,
    }


async def fetch_local_runtime(client: httpx.AsyncClient, settings: Settings) -> dict:
    response = await client.get("/props", timeout=5)
    response.raise_for_status()
    properties = response.json()
    return {
        "vision": properties.get("modalities", {}).get("vision") is True,
        "context_size": properties.get("default_generation_settings", {}).get("n_ctx", settings.context_size),
        "provider": "local",
        "model_id": settings.model_id,
    }


async def probe_local_status(client: httpx.AsyncClient, settings: Settings, active_count: int) -> dict:
    online = False
    runtime = {"vision": False, "context_size": settings.context_size}
    try:
        health = await client.get("/health", timeout=2)
        models = await client.get("/v1/models", timeout=2)
        online = (
            health.status_code == 200
            and models.status_code == 200
            and settings.model_id in [item["id"] for item in models.json()["data"]]
        )
        if online:
            runtime = await fetch_local_runtime(client, settings)
    except (httpx.HTTPError, KeyError, ValueError) as error:
        logger.warning("Local model status probe failed: %s", error)
    return {
        "online": online,
        "name": "Qwen3.5-9B",
        "model_id": settings.model_id,
        "quantization": "Q4_K_M",
        "context_size": runtime["context_size"],
        "image_input": online and runtime["vision"],
        "mode": "标准模式",
        "active_requests": active_count,
        "default_output_tokens": settings.default_output_tokens,
        "max_output_tokens": settings.max_output_tokens,
        "provider": "local",
        "ready": online,
    }


async def probe_cloud_connection(cloud: CloudRegistry, cloud_client: httpx.AsyncClient) -> dict:
    config = cloud.load()
    key = cloud.key(config)
    if not config.base_url or not config.model_id or not key:
        raise HTTPException(422, "请先保存云端地址、模型，并在本机终端配置密钥。")
    try:
        response = await cloud_client.get(
            config.base_url + "/models",
            headers={"Authorization": "Bearer " + key},
            timeout=10,
        )
        if response.status_code != 200:
            message = (
                "该服务未提供模型列表接口，尚无法验证；可按服务商文档检查配置后尝试聊天。"
                if response.status_code in {404, 405}
                else cloud_error(response.status_code)
            )
            cloud.record_check(config, key, False, message)
        else:
            found = config.model_id in [model.get("id") for model in response.json().get("data", [])]
            message = (
                "连接成功，模型列表中已找到所选模型；尚未发送聊天请求。"
                if found
                else "连接成功，但模型列表中没有该模型，请核对名称和权限。"
            )
            cloud.record_check(config, key, found, message)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning("Cloud connection test failed: %s", error)
        cloud.record_check(config, key, False, "无法验证云端连接，请检查地址、网络、代理和服务响应格式。")
    return cloud.public()
