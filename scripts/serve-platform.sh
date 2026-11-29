#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python_bin="$HOME/.venvs/personal-qwen/bin/python"
if [[ ! -x "$python_bin" || ! -f "$project_root/frontend/dist/index.html" ]]; then
    echo 'Install backend dependencies and build frontend first; see docs/platform.md.' >&2
    exit 1
fi
"$python_bin" - <<'PY'
import socket
with socket.socket() as connection:
    connection.settimeout(1)
    if connection.connect_ex(('127.0.0.1', 8010)) == 0:
        raise SystemExit('Port 8010 is already in use.')
PY
mkdir -p "$project_root/logs/platform"
printf '%s\n' "$$" > "$project_root/logs/platform/server.pid"
cd "$project_root"
exec "$python_bin" -m uvicorn backend.app:app --host 127.0.0.1 --port 8010
