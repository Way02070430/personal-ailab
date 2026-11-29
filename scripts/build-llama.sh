#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
lock_file="$project_root/configs/llama-cpp.lock.json"
readarray -t build_config < <(python3 - "$lock_file" <<'PY'
import json
import sys
config = json.load(open(sys.argv[1]))
for key in ["repository", "commit", "cuda_architectures", "build_type"]:
    print(config[key])
for target in config["targets"]:
    print(target)
PY
)
repository="${build_config[0]}"
commit="${build_config[1]}"
source_dir="$project_root/third_party/llama.cpp"
build_dir="${XDG_CACHE_HOME:-$HOME/.cache}/personal-qwen/llama.cpp/$commit/cuda-release"
log_dir="$project_root/logs/llama-cpp"
jobs="${BUILD_JOBS:-4}"

if [[ -x /usr/local/cuda/bin/nvcc ]]; then
    export CUDA_HOME=/usr/local/cuda
    export PATH="$CUDA_HOME/bin:$PATH"
fi

mkdir -p "$log_dir"
if [[ ! -e "$source_dir" ]]; then
    mkdir -p "$(dirname -- "$source_dir")"
    git clone --no-checkout --depth 1 "$repository" "$source_dir"
    git -C "$source_dir" fetch --depth 1 origin "$commit"
    git -C "$source_dir" checkout --detach "$commit"
fi
if [[ "$(git -C "$source_dir" rev-parse HEAD)" != "$commit" ]]; then
    printf 'Source version differs from %s. Inspect it before rebuilding.\n' "$lock_file" >&2
    exit 1
fi
if [[ -n "$(git -C "$source_dir" status --porcelain --untracked-files=no)" ]]; then
    printf 'Source has tracked changes. Inspect them before rebuilding.\n' >&2
    exit 1
fi

cmake -S "$source_dir" -B "$build_dir" -G Ninja \
    -DCMAKE_BUILD_TYPE="${build_config[3]}" \
    -DGGML_CUDA=ON \
    -DCMAKE_CUDA_ARCHITECTURES="${build_config[2]}" \
    -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_EXAMPLES=OFF \
    -DLLAMA_BUILD_UI=OFF \
    -DLLAMA_OPENSSL=ON \
    2>&1 | tee "$log_dir/configure.log"
cmake --build "$build_dir" --parallel "$jobs" --target "${build_config[@]:4}" \
    2>&1 | tee "$log_dir/build.log"

printf '\nBuilt binaries: %s/bin\n' "$build_dir"
