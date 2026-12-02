import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class CloudConfig(BaseModel):
    base_url: str = Field(default="", max_length=2048)
    model_id: str = Field(default="", max_length=200)
    name: str = Field(default="云端模型", min_length=1, max_length=80)
    context_size: int = Field(default=32768, ge=1024, le=2000000)
    default_output_tokens: int | None = Field(default=None, ge=32, le=2000000)
    max_output_tokens: int | None = Field(default=None, ge=32, le=2000000)
    image_input: bool = False
    include_usage: bool = True
    thinking_mode: Literal["default", "disabled", "enabled"] = "default"

    @field_validator("base_url")
    @classmethod
    def validate_url(cls, value):
        value = value.strip().rstrip("/")
        if not value:
            return value
        if any(char.isspace() for char in value):
            raise ValueError("API 地址不能包含空白字符。")
        parsed = urlsplit(value)
        try:
            parsed.port
        except ValueError:
            raise ValueError("端口无效。")
        if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("请填写不含密钥、用户名、查询参数的 API Base URL。")
        if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}):
            raise ValueError("云端 API 必须使用 HTTPS；HTTP 仅允许本机测试。")
        return value

    @field_validator("model_id", "name")
    @classmethod
    def trim_text(cls, value):
        return value.strip()

    @model_validator(mode="after")
    def validate_budgets(self):
        if self.max_output_tokens is not None and self.max_output_tokens >= self.context_size:
            raise ValueError("最大输出必须小于上下文窗口。")
        if self.default_output_tokens is not None and self.default_output_tokens >= self.context_size:
            raise ValueError("默认输出预算必须小于上下文窗口。")
        if (
            self.default_output_tokens is not None
            and self.max_output_tokens is not None
            and self.default_output_tokens > self.max_output_tokens
        ):
            raise ValueError("默认输出预算不能超过最大输出。")
        if not self.name:
            raise ValueError("显示名称不能为空。")
        return self

    @property
    def route_key(self):
        return hashlib.sha256(f"{self.base_url}\n{self.model_id}".encode()).hexdigest()


class CloudRegistry:
    """Config is public metadata. A separate owner-only file binds credentials to a URL."""
    def __init__(self, directory: Path):
        self.directory = directory
        self.config_path = directory / "cloud-config.json"
        self.key_path = directory / "cloud-credential.json"
        self.check = None

    def load(self):
        if not self.config_path.exists():
            return CloudConfig()
        return CloudConfig.model_validate_json(self.config_path.read_text(encoding="utf-8"))

    def write_private(self, path, value):
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
        try:
            with temporary.open("x", encoding="utf-8") as stream:
                os.chmod(temporary, 0o600)
                json.dump(value, stream, ensure_ascii=False, indent=2)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    def save(self, config):
        self.write_private(self.config_path, config.model_dump())
        self.check = None

    def key(self, config):
        if not self.key_path.exists():
            return None
        saved = json.loads(self.key_path.read_text(encoding="utf-8"))
        # Changing the endpoint never forwards an old service's credential to a new service.
        return saved.get("api_key") if saved.get("base_url") == config.base_url else None

    def set_key(self, value):
        config = self.load()
        if not config.base_url or not config.model_id:
            raise ValueError("请先在平台保存云端 API 地址和模型名称。")
        value = value.strip()
        if not value or len(value) > 4096 or not value.isascii() or any(char.isspace() for char in value):
            raise ValueError("密钥不能为空，不能包含空白字符，且必须为 ASCII 字符。")
        self.write_private(self.key_path, {"base_url": config.base_url, "api_key": value})
        self.check = None

    def public(self):
        config = self.load()
        key = self.key(config)
        key_set = bool(key)
        checked = self.check
        if checked and (checked["_route_key"] != config.route_key or checked["_credential_hash"] != hashlib.sha256((key or "").encode()).hexdigest()):
            checked = None
        return {**config.model_dump(), "provider": "cloud", "key_set": key_set,
                "ready": bool(config.base_url and config.model_id and key_set),
                "connection": {k: v for k, v in checked.items() if not k.startswith("_")} if checked else None}

    def record_check(self, config, key, ok, message):
        self.check = {"_route_key": config.route_key, "_credential_hash": hashlib.sha256(key.encode()).hexdigest(),
                      "ok": ok, "message": message}


def cloud_error(status):
    if status in {401, 403}:
        return "云端鉴权失败，请检查后端密钥和模型访问权限。"
    if status == 429:
        return "云端请求受限，请检查额度、余额或速率限制后重试。"
    if status == 404:
        return "云端接口或模型不存在，请检查 Base URL 和模型名称。"
    if status in {400, 413, 422}:
        return "云端拒绝了请求，请检查该模型支持的输出预算、上下文和图片参数。"
    return f"云端服务暂时无法处理请求（HTTP {status}），请稍后重试。"
