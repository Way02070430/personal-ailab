"""Image attachment validation/storage and prompt/message assembly."""
import base64
import io
from pathlib import Path
import re
from uuid import uuid4

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

from .providers import CloudConfig
from .settings import Settings

Image.MAX_IMAGE_PIXELS = 20_000_000

ALLOWED_DATA_URI_PREFIXES = {
    "data:image/png;base64",
    "data:image/jpeg;base64",
    "data:image/webp;base64",
}
VISION_CAPABILITY_PATTERN = re.compile(
    r"(?:你|您)(?:现在|目前|当前|到底|真的)?(?:可以|能|会|支持|能不能|会不会|不能|能否|可否|是否能|是否可以|是否支持|可不可以|支持不支持)?"
    r"(?:直接)?(?:识图|看图|(?:识别|看懂|理解|分析|查看)(?:我(?:上传|发)的)?图片)(?:吗|么|不|吗还是不能)?[？?。！!\s]*"
)


def save_image(data_uri: str, directory: Path) -> str:
    prefix, separator, encoded = data_uri.partition(",")
    if not separator or prefix not in ALLOWED_DATA_URI_PREFIXES:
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


def build_system_prompt(settings: Settings, runtime: dict) -> str:
    if runtime.get("provider") == "cloud":
        vision_description = (
            "用户将此云端模型配置为支持图片，请根据实际收到的图片分析。"
            if runtime["vision"]
            else "此云端模型尚未配置图片输入能力，不要声称已经看到图片。"
        )
        source_description = "通过用户配置的云端 API 调用，能力与上下文数值来自用户配置，"
    else:
        vision_description = (
            "本服务已确认启用视觉能力，支持文字和用户实际上传的图片。"
            "用户可点击输入框旁的图片按钮，上传 PNG、JPEG 或 WebP 后提问。"
            "你可以分析收到的图片，不要误称自己是纯文本模型或无法识图。"
            if runtime["vision"]
            else "本服务当前未确认视觉能力可用，不要声称已经看到图片。"
        )
        source_description = "本地 Q4_K_M 量化，"
    return (
        "你是一个技术学习助手。请用中文清楚地回答，必要时给出代码和步骤；不确定时说明原因。\n"
        f"当前平台的部署信息：模型 {runtime.get('model_id', settings.model_id)}，"
        f"{source_description}"
        f"上下文总窗口为 {runtime['context_size']} tokens，包含系统提示、历史、当前输入和输出。\n"
        f"{vision_description}"
        "如果用户未附图片，请邀请其上传；不要编造未收到的图片内容。"
        "关于当前能力和上下文大小，以上部署信息优先于历史回答中可能出现的错误自述。"
        "数学公式请使用 LaTeX：行内用 $...$，独立公式用 $$...$$；不要将公式放入代码块。"
    )


def _encode_user_content(message: dict, image_dir: Path):
    content = message["content"]
    if not message["image"]:
        return content
    encoded = base64.b64encode((image_dir / message["image"]).read_bytes()).decode()
    return [
        {"type": "text", "text": content or "请描述这张图片。"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + encoded}},
    ]


def model_messages(conversation: dict, user_id: str, image_dir: Path, settings: Settings, runtime: dict) -> list[dict]:
    result = [{"role": "system", "content": build_system_prompt(settings, runtime)}]
    messages = conversation["messages"]
    assistants = {message["request_id"]: message for message in messages if message["role"] == "assistant"}
    for message in messages:
        if message["role"] != "user":
            continue
        assistant = assistants.get(message["request_id"])
        is_completed_turn = assistant and assistant["status"] in {"completed", "stopped"} and assistant["content"]
        if message["id"] != user_id and not is_completed_turn:
            continue
        result.append({"role": "user", "content": _encode_user_content(message, image_dir)})
        if message["id"] != user_id:
            result.append({"role": "assistant", "content": assistant["content"]})
    return result


def match_vision_capability_reply(content: str, has_image: bool, runtime: dict, config: CloudConfig | None) -> str | None:
    if has_image or not VISION_CAPABILITY_PATTERN.fullmatch(content):
        return None
    if config is not None:
        return (
            "当前云端模型被配置为支持图片输入，可上传图片后实际验证。"
            if config.image_input
            else "当前云端模型未配置图片输入能力。可切换至本地模型分析图片。"
        )
    return (
        "可以。当前推理服务已确认启用视觉能力。请点击输入框旁的图片按钮上传 PNG、JPEG 或 WebP 图片，再提出问题；我会根据实际收到的图片分析。"
        if runtime["vision"]
        else "当前推理服务未启用视觉能力，暂时无法分析图片。请检查视觉投影器是否已加载。"
    )
