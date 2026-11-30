import ast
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


def test_backup_script_create_snapshot_rejects_symlink_backup_dir(tmp_path):
    backup = load_script("backup-platform.py", "backup_platform_mod")
    data = tmp_path / "data"
    data.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (data / "backups").symlink_to(outside, target_is_directory=True)

    with pytest.raises(RuntimeError, match="symlink"):
        backup.create_snapshot(data)


def test_benchmark_parse_args_and_completion_stream():
    import httpx

    bench = load_script("benchmark-inference.py", "benchmark_inference_mod")
    parsed = bench.parse_args(["--repeats", "2", "--output-tokens", "32", "--prompt-tokens", "64", "128"])
    assert parsed.repeats == 2
    assert parsed.output_tokens == 32
    assert parsed.prompt_tokens == [64, 128]

    with pytest.raises(SystemExit):
        bench.parse_args(["--repeats", "99"])

    sse_body = (
        'data: {"content":"hi","stop":false}\n'
        'data: {"content":"","stop":true,"tokens_cached":10,'
        '"timings":{"predicted_n":16,"prompt_per_second":100.0,"predicted_per_second":50.0,"prompt_ms":10.0,"predicted_ms":20.0}}\n'
    )

    def handler(request):
        return httpx.Response(200, text=sse_body)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = bench.run_completion(client, [1, 2, 3], 16)
    assert result["tokens_cached"] == 10
    assert result["timings"]["predicted_n"] == 16


def test_all_python_scripts_import_safely_and_meet_quality_gates():
    library_modules = {"platform_session.py", "process_control.py"}
    oversized = []
    empty_excepts = []
    missing_main_guard = []

    for path in sorted(SCRIPTS_DIR.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                if length > 50:
                    oversized.append((path.name, node.name, length))
            if isinstance(node, ast.ExceptHandler):
                if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                    empty_excepts.append((path.name, node.lineno))
        if path.name not in library_modules and 'if __name__ == "__main__":' not in source:
            missing_main_guard.append(path.name)
        mod = load_script(path.name, f"script_gate_{path.stem.replace('-', '_')}")
        assert mod is not None

    assert oversized == [], f"Script functions exceeding 50 lines: {oversized}"
    assert empty_excepts == [], f"Empty except: pass in scripts: {empty_excepts}"
    assert missing_main_guard == [], f"Missing __main__ guard: {missing_main_guard}"


def test_all_shell_and_powershell_scripts_enable_strict_error_modes():
    sh_files = sorted(SCRIPTS_DIR.glob("*.sh"))
    ps1_files = sorted(SCRIPTS_DIR.glob("*.ps1"))
    assert len(sh_files) >= 10
    assert len(ps1_files) >= 3

    for path in sh_files:
        text = path.read_text(encoding="utf-8")
        assert "set -euo pipefail" in text, f"{path.name} missing set -euo pipefail"
    for path in ps1_files:
        text = path.read_text(encoding="utf-8")
        assert "$ErrorActionPreference = 'Stop'" in text, f"{path.name} missing ErrorActionPreference Stop"


