from dataclasses import dataclass
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _parse_optional_positive_int(raw: str | None) -> int | None:
    if raw is None or not raw.strip():
        return None
    value = int(raw)
    return value if value > 0 else None


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    model_url: str
    model_id: str
    context_size: int = 32768
    default_output_tokens: int | None = None
    max_output_tokens: int | None = None
    secure_cookies: bool = False
    max_active_requests: int = 2
    member_cloud_daily_requests: int | None = None
    session_cookie: str = "qwen_session"
    deployment: str = "local"

    @classmethod
    def load(cls):
        model = json.loads((ROOT / "configs/qwen3.5-9b.json").read_text())
        server = model["server"]
        default_data = Path.home() / ".local/share/personal-qwen/platform"
        return cls(
            data_dir=Path(os.environ.get("PERSONAL_QWEN_DATA_DIR", default_data)),
            model_url=os.environ.get("PERSONAL_QWEN_MODEL_URL", f"http://{server['host']}:{server['port']}"),
            model_id=server["alias"],
            context_size=server["context_size"],
            default_output_tokens=server.get("default_output_tokens"),
            max_output_tokens=server.get("max_tokens"),
            secure_cookies=os.environ.get("PERSONAL_QWEN_SECURE_COOKIES", "0") == "1",
            max_active_requests=int(os.environ.get("PERSONAL_QWEN_MAX_ACTIVE_REQUESTS", "2")),
            member_cloud_daily_requests=_parse_optional_positive_int(
                os.environ.get("PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS")
            ),
            session_cookie=os.environ.get("PERSONAL_QWEN_SESSION_COOKIE", "qwen_session"),
            deployment=os.environ.get("PERSONAL_QWEN_DEPLOYMENT", "local"),
        )
