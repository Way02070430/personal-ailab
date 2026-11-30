import importlib.util
from pathlib import Path
import signal
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = ROOT / "scripts"


def load_script(filename: str, module_name: str | None = None):
    name = module_name or filename.removesuffix(".py").replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_process_control_missing_pid_file(tmp_path):
    pc = load_script("process_control.py")
    target = pc.ProcessTarget(
        label="platform",
        pid_file=tmp_path / "server.pid",
        verify=lambda proc, args: True,
        missing_message="No saved PID.",
        exited_message="Exited.",
        mismatch_message="Mismatch.",
        stopped_message="Stopped.",
        timeout_message="Timeout.",
    )
    with pytest.raises(SystemExit, match="No saved PID."):
        pc.stop_verified_process(target, proc_root=tmp_path / "proc")


def test_process_control_cleans_stale_pid_when_process_exited(tmp_path):
    pc = load_script("process_control.py")
    pid_file = tmp_path / "server.pid"
    pid_file.write_text("4321", encoding="utf-8")
    target = pc.ProcessTarget(
        label="platform",
        pid_file=pid_file,
        verify=lambda proc, args: True,
        missing_message="No saved PID.",
        exited_message="Process exited.",
        mismatch_message="Mismatch.",
        stopped_message="Stopped.",
        timeout_message="Timeout.",
    )
    with pytest.raises(SystemExit, match="Process exited."):
        pc.stop_verified_process(target, proc_root=tmp_path / "proc")
    assert not pid_file.exists()


def test_process_control_refuses_to_kill_mismatched_process(tmp_path):
    pc = load_script("process_control.py")
    pid_file = tmp_path / "server.pid"
    pid_file.write_text("9999", encoding="utf-8")
    proc_dir = tmp_path / "proc" / "9999"
    proc_dir.mkdir(parents=True)
    (proc_dir / "cmdline").write_bytes(b"python\0other.py\0")
    killed = []

    target = pc.ProcessTarget(
        label="platform",
        pid_file=pid_file,
        verify=lambda proc, args: b"uvicorn" in args,
        missing_message="No saved PID.",
        exited_message="Exited.",
        mismatch_message="Different process.",
        stopped_message="Stopped.",
        timeout_message="Timeout.",
    )
    with pytest.raises(SystemExit, match="Different process."):
        pc.stop_verified_process(target, proc_root=tmp_path / "proc", killer=lambda p, s: killed.append((p, s)))
    assert killed == []
    assert pid_file.exists()


def test_process_control_sends_sigterm_and_removes_pid_on_exit(tmp_path):
    pc = load_script("process_control.py")
    pid_file = tmp_path / "server.pid"
    pid_file.write_text("1234", encoding="utf-8")
    proc_dir = tmp_path / "proc" / "1234"
    proc_dir.mkdir(parents=True)
    (proc_dir / "cmdline").write_bytes(b"python\0uvicorn\0")
    killed = []

    def fake_kill(pid, sig):
        killed.append((pid, sig))
        (proc_dir / "cmdline").unlink()
        proc_dir.rmdir()

    target = pc.ProcessTarget(
        label="platform",
        pid_file=pid_file,
        verify=lambda proc, args: b"uvicorn" in args,
        missing_message="No saved PID.",
        exited_message="Exited.",
        mismatch_message="Mismatch.",
        stopped_message="Stopped cleanly.",
        timeout_message="Timeout.",
    )
    msg = pc.stop_verified_process(
        target,
        proc_root=tmp_path / "proc",
        killer=fake_kill,
        sleeper=lambda _: None,
        wait_steps=5,
    )
    assert msg == "Stopped cleanly."
    assert killed == [(1234, signal.SIGTERM)]
    assert not pid_file.exists()


def test_process_control_times_out_if_process_never_exits(tmp_path):
    pc = load_script("process_control.py")
    pid_file = tmp_path / "server.pid"
    pid_file.write_text("5678", encoding="utf-8")
    proc_dir = tmp_path / "proc" / "5678"
    proc_dir.mkdir(parents=True)
    (proc_dir / "cmdline").write_bytes(b"python\0uvicorn\0")

    target = pc.ProcessTarget(
        label="platform",
        pid_file=pid_file,
        verify=lambda proc, args: b"uvicorn" in args,
        missing_message="No saved PID.",
        exited_message="Exited.",
        mismatch_message="Mismatch.",
        stopped_message="Stopped.",
        timeout_message="Did not exit in time.",
    )
    with pytest.raises(SystemExit, match="Did not exit in time."):
        pc.stop_verified_process(
            target,
            proc_root=tmp_path / "proc",
            killer=lambda p, s: None,
            sleeper=lambda _: None,
            wait_steps=3,
        )
