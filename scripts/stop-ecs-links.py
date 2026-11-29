#!/usr/bin/env python3
"""Stop only this project's verified WSL forwarding processes."""
import argparse
import os
from pathlib import Path
import signal
import time

parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=["model", "view", "all"], default="all")
args = parser.parse_args()
script = str(Path(__file__).resolve().parent / "serve-ecs-link.sh").encode()
for mode in (["model", "view"] if args.mode == "all" else [args.mode]):
    pid_file = Path.home() / f".local/state/personal-qwen/ecs-{mode}.pid"
    if not pid_file.exists():
        print(f"No saved {mode} link PID.")
        continue
    pid = int(pid_file.read_text().strip())
    process = Path('/proc') / str(pid)
    if not process.exists():
        pid_file.unlink(missing_ok=True)
        continue
    arguments = (process / "cmdline").read_bytes().split(b'\0')
    if script not in arguments or mode.encode() not in arguments or (process / "exe").resolve().name != "bash":
        raise SystemExit(f"Saved {mode} PID belongs to another process; leaving it untouched.")
    os.kill(pid, signal.SIGTERM)
    for _ in range(100):
        if not process.exists():
            pid_file.unlink(missing_ok=True)
            print(f"Stopped ECS {mode} link.")
            break
        time.sleep(.1)
    else:
        raise SystemExit(f"Shutdown requested but {mode} link has not exited yet.")
