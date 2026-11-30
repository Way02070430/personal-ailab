#!/usr/bin/env python3
"""Stop the verified local Qwen3.5-9B llama.cpp inference server."""
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from process_control import ProcessTarget, stop_verified_process


def build_target(root: Path | None = None) -> ProcessTarget:
    project_root = root or Path(__file__).resolve().parent.parent
    lock = json.loads((project_root / "configs/llama-cpp.lock.json").read_text(encoding="utf-8"))
    expected_binary = Path.home() / ".cache/personal-qwen/llama.cpp" / lock["commit"] / "cuda-release/bin/llama"
    config = json.loads((project_root / "configs/qwen3.5-9b.json").read_text(encoding="utf-8"))
    model_name = next(item["filename"] for item in config["files"] if item["role"] == "model")
    expected_model = str(project_root / config["model_directory"] / model_name).encode()

    def verify(process: Path, arguments: list[bytes]) -> bool:
        return (
            (process / "exe").resolve() == expected_binary.resolve()
            and expected_model in arguments
            and b"serve" in arguments
        )

    return ProcessTarget(
        label="qwen",
        pid_file=project_root / "logs/qwen3.5-9b/server.pid",
        verify=verify,
        missing_message="No saved server PID. The service may already be stopped.",
        exited_message="The saved process has exited.",
        mismatch_message="Saved PID belongs to a different process; leaving it untouched.",
        stopped_message="Qwen3.5-9B stopped.",
        timeout_message="Shutdown requested; the server has not exited yet.",
    )


def main() -> None:
    print(stop_verified_process(build_target()))


if __name__ == "__main__":
    main()
