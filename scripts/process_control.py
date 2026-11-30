"""Shared PID verification and graceful SIGTERM helper for local service stop scripts."""
from dataclasses import dataclass
import os
from pathlib import Path
import signal
import time
from typing import Callable


@dataclass(frozen=True)
class ProcessTarget:
    label: str
    pid_file: Path
    verify: Callable[[Path, list[bytes]], bool]
    missing_message: str
    exited_message: str
    mismatch_message: str
    stopped_message: str
    timeout_message: str
    raise_on_missing: bool = True
    raise_on_exited: bool = True


def _handle_absent(message: str, should_raise: bool) -> str:
    if should_raise:
        raise SystemExit(message)
    return message


def stop_verified_process(
    target: ProcessTarget,
    *,
    proc_root: Path = Path("/proc"),
    killer: Callable[[int, int], None] = os.kill,
    sleeper: Callable[[float], None] = time.sleep,
    wait_steps: int = 100,
    interval: float = 0.1,
) -> str:
    if not target.pid_file.exists():
        return _handle_absent(target.missing_message, target.raise_on_missing)
    pid = int(target.pid_file.read_text(encoding="utf-8").strip())
    process = proc_root / str(pid)
    if not process.exists():
        target.pid_file.unlink(missing_ok=True)
        return _handle_absent(target.exited_message, target.raise_on_exited)
    arguments = (process / "cmdline").read_bytes().split(b"\0")
    if not target.verify(process, arguments):
        raise SystemExit(target.mismatch_message)
    killer(pid, signal.SIGTERM)
    for _ in range(wait_steps):
        if not process.exists():
            target.pid_file.unlink(missing_ok=True)
            return target.stopped_message
        sleeper(interval)
    raise SystemExit(target.timeout_message)
