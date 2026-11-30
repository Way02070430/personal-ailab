#!/usr/bin/env python3
"""Stop the verified local Personal Qwen platform process."""
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from process_control import ProcessTarget, stop_verified_process


def build_target(root: Path | None = None) -> ProcessTarget:
    project_root = root or Path(__file__).resolve().parent.parent
    expected_python = Path.home() / ".venvs/personal-qwen/bin/python"

    def verify(process: Path, arguments: list[bytes]) -> bool:
        return (
            (process / "exe").resolve() == expected_python.resolve()
            and b"uvicorn" in arguments
            and b"backend.app:app" in arguments
            and (process / "cwd").resolve() == project_root
        )

    return ProcessTarget(
        label="platform",
        pid_file=project_root / "logs/platform/server.pid",
        verify=verify,
        missing_message="No saved platform PID.",
        exited_message="The saved platform process has exited.",
        mismatch_message="Saved PID belongs to a different process; leaving it untouched.",
        stopped_message="Personal Qwen platform stopped.",
        timeout_message="Shutdown requested; the platform has not exited yet.",
    )


def main() -> None:
    print(stop_verified_process(build_target()))


if __name__ == "__main__":
    main()
