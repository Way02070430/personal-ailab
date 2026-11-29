#!/usr/bin/env python3
import os
from pathlib import Path
import signal
import time

root = Path(__file__).resolve().parent.parent
pid_file = root / "logs/platform/server.pid"
if not pid_file.exists():
    raise SystemExit("No saved platform PID.")
pid = int(pid_file.read_text().strip())
process = Path("/proc") / str(pid)
if not process.exists():
    pid_file.unlink()
    raise SystemExit("The saved platform process has exited.")
arguments = (process / "cmdline").read_bytes().split(b"\0")
expected_python = Path.home() / ".venvs/personal-qwen/bin/python"
if (process / "exe").resolve() != expected_python.resolve() or b"uvicorn" not in arguments or b"backend.app:app" not in arguments or (process / "cwd").resolve() != root:
    raise SystemExit("Saved PID belongs to a different process; leaving it untouched.")
os.kill(pid, signal.SIGTERM)
for _ in range(100):
    if not process.exists():
        pid_file.unlink(missing_ok=True)
        print("Personal Qwen platform stopped.")
        break
    time.sleep(0.1)
else:
    raise SystemExit("Shutdown requested; the platform has not exited yet.")
