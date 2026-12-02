#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
readarray -t args < <(python3 - "$project_root" <<'PY'
import json
from pathlib import Path
import socket
import sys
root = Path(sys.argv[1])
config = json.loads((root / "configs/qwen3.5-9b.json").read_text())
directory = root / config["model_directory"]
files = {item["role"]: directory / item["filename"] for item in config["files"]}
for path in files.values():
    if not path.is_file():
        raise SystemExit(f"Download model files first: {path}")
settings = config["server"]
with socket.socket() as connection:
    connection.settimeout(1)
    if connection.connect_ex((settings["host"], settings["port"])) == 0:
        raise SystemExit(f"Port {settings['port']} is already in use.")
predict = settings.get("max_tokens")
options = {
    "--model": str(files["model"]),
    "--mmproj": str(files["projector"]),
    "--host": settings["host"],
    "--port": settings["port"],
    "--alias": settings["alias"],
    "--ctx-size": settings["context_size"],
    "--parallel": settings["parallel"],
    "--predict": predict if predict and predict > 0 else -1,
    "--gpu-layers": "all",
    "--fit": "off",
    "--temp": settings["temperature"],
    "--top-p": settings["top_p"],
    "--top-k": settings["top_k"],
    "--min-p": settings["min_p"],
    "--presence-penalty": settings["presence_penalty"],
    "--repeat-penalty": settings["repeat_penalty"],
    "--reasoning": "on" if settings["enable_thinking"] else "off",
}
for key, value in options.items():
    print(key)
    print(value)
PY
)
if [[ ${#args[@]} -eq 0 ]]; then
    exit 1
fi
mkdir -p "$project_root/logs/qwen3.5-9b"
printf '%s\n' "$$" > "$project_root/logs/qwen3.5-9b/server.pid"
exec bash "$project_root/scripts/llama.sh" serve "${args[@]}" "$@"
