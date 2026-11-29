#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
commit="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["commit"])' "$project_root/configs/llama-cpp.lock.json")"
binary="${XDG_CACHE_HOME:-$HOME/.cache}/personal-qwen/llama.cpp/$commit/cuda-release/bin/llama"

if [[ ! -x "$binary" ]]; then
    printf 'Build llama.cpp first: bash %s/scripts/build-llama.sh\n' "$project_root" >&2
    exit 1
fi
exec "$binary" "$@"
