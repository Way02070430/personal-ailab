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


def test_caddyfile_https_configures_www_permanent_redirect():
    caddyfile = (ROOT / "deploy/Caddyfile.https").read_text(encoding="utf-8")
    assert "www.{$SITE_DOMAIN}" in caddyfile
    assert "redir https://{$SITE_DOMAIN}{uri} 308" in caddyfile
    assert "{$SITE_DOMAIN}" in caddyfile
    assert "reverse_proxy 127.0.0.1:18011" in caddyfile


def test_check_ecs_platform_parse_args_and_public_verifiers():
    import httpx

    mod = load_script("check-ecs-platform.py", "check_ecs_platform_mod")
    defaults = mod.parse_args([])
    assert defaults.base_url == "http://127.0.0.1:8012"
    assert defaults.www_host == ""
    assert defaults.expect_icp == ""

    custom = mod.parse_args(
        [
            "--base-url",
            "https://wang-ailab.cn/",
            "--www-host",
            "www.wang-ailab.cn",
            "--expect-icp",
            "湘ICP备2026059213号",
            "--output",
            "reports/ecs-public-https-smoke.json",
        ]
    )
    assert custom.base_url == "https://wang-ailab.cn"
    assert custom.www_host == "www.wang-ailab.cn"
    assert custom.expect_icp == "湘ICP备2026059213号"

    def redirect_handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == "http://wang-ailab.cn/":
            return httpx.Response(308, headers={"Location": "https://wang-ailab.cn/"})
        if str(request.url) == "https://www.wang-ailab.cn/":
            return httpx.Response(308, headers={"Location": "https://wang-ailab.cn/"})
        return httpx.Response(200)

    redir_info = mod.check_www_redirect(
        "www.wang-ailab.cn", "https://wang-ailab.cn", transport=httpx.MockTransport(redirect_handler)
    )
    assert redir_info["http_to_https_status"] == 308
    assert redir_info["www_https_status"] == 308
    assert redir_info["www_location"] == "https://wang-ailab.cn/"

    def bad_redirect_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="no redirect")

    with pytest.raises(AssertionError):
        mod.check_www_redirect(
            "www.wang-ailab.cn", "https://wang-ailab.cn", transport=httpx.MockTransport(bad_redirect_handler)
        )

    def asset_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return httpx.Response(200, text='<html><script type="module" src="/assets/index-abc.js"></script></html>')
        if request.url.path == "/assets/index-abc.js":
            return httpx.Response(200, text='const icp="湘ICP备2026059213号",u="https://beian.miit.gov.cn/";')
        return httpx.Response(404)

    with httpx.Client(base_url="https://wang-ailab.cn", transport=httpx.MockTransport(asset_handler)) as client:
        icp_info = mod.check_icp_notice(client, "湘ICP备2026059213号")
        assert icp_info["verified_in"] == "/assets/index-abc.js"
        assert icp_info["miit_url_present"] is True
        with pytest.raises(AssertionError):
            mod.check_icp_notice(client, "浙ICP备00000000号")


def test_check_ecs_platform_enforces_secure_cookie_on_https():
    import httpx

    mod = load_script("check-ecs-platform.py", "check_ecs_platform_cookie_mod")
    insecure_headers = [("set-cookie", "qwen_ecs_session=tok123; HttpOnly; Path=/; SameSite=lax")]
    secure_headers = [("set-cookie", "qwen_ecs_session=tok123; HttpOnly; Path=/; SameSite=lax; Secure")]

    with httpx.Client(base_url="http://127.0.0.1:8012") as http_client:
        http_client.cookies.set("qwen_ecs_session", "tok123")
        res_http = httpx.Response(200, headers=insecure_headers)
        info_http = mod.check_session_cookie(res_http, http_client, is_https=False)
        assert info_http["httponly"] is True
        assert info_http["secure"] is False

    with httpx.Client(base_url="https://wang-ailab.cn") as https_client:
        https_client.cookies.set("qwen_ecs_session", "tok123")
        with pytest.raises(AssertionError):
            mod.check_session_cookie(httpx.Response(200, headers=insecure_headers), https_client, is_https=True)
        info_https = mod.check_session_cookie(httpx.Response(200, headers=secure_headers), https_client, is_https=True)
        assert info_https["secure"] is True
        assert info_https["httponly"] is True


def test_ssh_tcp_clamp_and_tunnel_pmtu_guards():
    import os
    import socket
    import threading
    import httpx

    mod = load_script("ssh_tcp_clamp.py", "ssh_tcp_clamp_mod")
    parsed = mod.parse_args(["example.com", "22"])
    assert parsed.host == "example.com"
    assert parsed.port == 22
    assert parsed.maxseg == 1360

    with pytest.raises(SystemExit):
        mod.parse_args(["example.com", "22", "--maxseg", "9999"])

    received = []
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def echo_once():
        conn, _ = server.accept()
        with conn:
            data = b""
            while len(data) < 65536:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            received.append(data)
            conn.sendall(b"ACK:" + str(len(data)).encode())

    worker = threading.Thread(target=echo_once, daemon=True)
    worker.start()

    in_r, in_w = os.pipe()
    out_r, out_w = os.pipe()
    try:
        os.write(in_w, b"A" * 65536)
        os.close(in_w)
        with mod.open_clamped_socket("127.0.0.1", port, maxseg=1360) as client_sock:
            mod.relay_stdio(client_sock, in_fd=in_r, out_fd=out_w)
        os.close(out_w)
        output = os.read(out_r, 64)
        assert output == b"ACK:65536"
    finally:
        for fd in (in_r, out_r):
            os.close(fd)
        server.close()
        worker.join(timeout=2)

    assert received == [b"A" * 65536]

    script = (SCRIPTS_DIR / "serve-ecs-link.sh").read_text(encoding="utf-8")
    assert "KexAlgorithms=curve25519-sha256" in script
    assert "ssh_tcp_clamp.py" in script

    check_mod = load_script("check-ecs-platform.py", "check_ecs_platform_transport_mod")
    transport = check_mod._default_transport()
    assert isinstance(transport, httpx.HTTPTransport)


def test_local_config_serve_qwen_and_compose_unlimited_defaults():
    import json

    model_cfg = json.loads((ROOT / "configs/qwen3.5-9b.json").read_text(encoding="utf-8"))
    assert model_cfg["server"]["max_tokens"] is None
    assert model_cfg["server"]["default_output_tokens"] is None

    serve_script = (SCRIPTS_DIR / "serve-qwen.sh").read_text(encoding="utf-8")
    assert "--predict" in serve_script
    assert "-1" in serve_script

    compose = (ROOT / "deploy/compose.yaml").read_text(encoding="utf-8")
    assert 'PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS: "0"' in compose


