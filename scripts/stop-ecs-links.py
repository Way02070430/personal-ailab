#!/usr/bin/env python3
"""Stop only this project's verified WSL forwarding processes."""
import argparse
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from process_control import ProcessTarget, stop_verified_process


def build_target(mode: str, script_path: Path | None = None) -> ProcessTarget:
    script = str(script_path or (Path(__file__).resolve().parent / "serve-ecs-link.sh")).encode()
    mode_bytes = mode.encode()

    def verify(process: Path, arguments: list[bytes]) -> bool:
        return script in arguments and mode_bytes in arguments and (process / "exe").resolve().name == "bash"

    return ProcessTarget(
        label=f"ecs-{mode}",
        pid_file=Path.home() / f".local/state/personal-qwen/ecs-{mode}.pid",
        verify=verify,
        missing_message=f"No saved {mode} link PID.",
        exited_message="",
        mismatch_message=f"Saved {mode} PID belongs to another process; leaving it untouched.",
        stopped_message=f"Stopped ECS {mode} link.",
        timeout_message=f"Shutdown requested but {mode} link has not exited yet.",
        raise_on_missing=False,
        raise_on_exited=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["model", "view", "all"], default="all")
    args = parser.parse_args()
    modes = ["model", "view"] if args.mode == "all" else [args.mode]
    for mode in modes:
        message = stop_verified_process(build_target(mode))
        if message:
            print(message)


if __name__ == "__main__":
    main()
