#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
build_dir="${XDG_CACHE_HOME:-$HOME/.cache}/personal-qwen/labs/cuda-memory"
mkdir -p "$build_dir" "$project_root/reports"
nvcc="${CUDA_HOME:-/usr/local/cuda-12.8}/bin/nvcc"
"$nvcc" -O3 -std=c++17 -arch=sm_120a -lineinfo \
  "$project_root/labs/cuda-memory/access.cu" -o "$build_dir/access"
"$build_dir/access" > "$build_dir/result.json"
python3 - "$build_dir/result.json" "$project_root/reports/cuda-memory.json" <<'PY'
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
report = json.loads(Path(sys.argv[1]).read_text())
report["checked_at"] = datetime.now(timezone.utc).isoformat()
report["scope"] = "standalone access experiment; not an LLM speedup"
Path(sys.argv[2]).write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
PY
