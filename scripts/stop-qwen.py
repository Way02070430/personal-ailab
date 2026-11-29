#!/usr/bin/env python3
import json
import os
from pathlib import Path
import signal
import time

root = Path(__file__).resolve().parent.parent
pid_file = root / "logs/qwen3.5-9b/server.pid"
if not pid_file.exists():
    raise SystemExit("No saved server PID. The service may already be stopped.")
pid = int(pid_file.read_text().strip())
process = Path("/proc") / str(pid)
if not process.exists():
    pid_file.unlink()
    raise SystemExit("The saved process has exited.")
lock = json.loads((root / "configs/llama-cpp.lock.json").read_text())
expected_binary = Path.home() / ".cache/personal-qwen/llama.cpp" / lock["commit"] / "cuda-release/bin/llama"
config = json.loads((root / "configs/qwen3.5-9b.json").read_text())
model_name = next(item["filename"] for item in config["files"] if item["role"] == "model")
expected_model = str(root / config["model_directory"] / model_name).encode()
arguments = (process / "cmdline").read_bytes().split(b"\0")
if (process / "exe").resolve() != expected_binary.resolve() or expected_model not in arguments or b"serve" not in arguments:
    raise SystemExit("Saved PID belongs to a different process; leaving it untouched.")
os.kill(pid, signal.SIGTERM)
for _ in range(100):
    if not process.exists():
        pid_file.unlink(missing_ok=True)
        print("Qwen3.5-9B stopped.")
        break
    time.sleep(0.1)
else:
    raise SystemExit("Shutdown requested; the server has not exited yet.")
