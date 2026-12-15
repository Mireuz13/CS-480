from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_minilab12_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SandboxSecurityError = mod.SandboxSecurityError
WorkspaceSandboxRunner = mod.WorkspaceSandboxRunner
SandboxedMCPServer = mod.SandboxedMCPServer
LocalStdioMCPClient = mod.LocalStdioMCPClient


def test_sandbox_runner_allows_safe_commands_inside_workspace(tmp_path: Path) -> None:
    (tmp_path / "hello.txt").write_text("one\ntwo\nthree\n", encoding="utf-8")
    runner = WorkspaceSandboxRunner(tmp_path)
    rc, out, _err = runner.run_command("wc -l hello.txt")
    assert rc == 0
    assert "3" in out


def test_sandbox_runner_blocks_metachars_disallowed_cmds_and_traversal(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("ok", encoding="utf-8")
    runner = WorkspaceSandboxRunner(tmp_path)
    for cmd in ("ls; whoami", "cat a.txt | wc", "rm a.txt", "/bin/ls", "cat ../secret", "find . -delete"):
        with pytest.raises(SandboxSecurityError):
            runner.run_command(cmd)


def test_sandbox_runner_blocks_symlink_escape(tmp_path: Path) -> None:
    (tmp_path / "link_out").symlink_to(Path("/etc/passwd"))
    runner = WorkspaceSandboxRunner(tmp_path)
    with pytest.raises(SandboxSecurityError):
        runner.read_file("link_out")
    with pytest.raises(SandboxSecurityError):
        runner.run_command("cat link_out")


def test_sandbox_runner_sanitizes_env_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CS480_FAKE_SECRET", "super-secret-value")
    runner = WorkspaceSandboxRunner(tmp_path, allowed_commands=("printenv",))
    rc, out, _ = runner.run_command("printenv")
    assert rc == 0
    assert "CS480_FAKE_SECRET" not in out


def test_server_ignores_notifications_without_stdout_pollution(tmp_path: Path) -> None:
    srv = SandboxedMCPServer(tmp_path)
    assert srv.handle_payload({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert srv.initialized is True


def test_server_serve_forever_keeps_stdout_strictly_ndjson(tmp_path: Path) -> None:
    (tmp_path / "doc.md").write_text("# Lab\n", encoding="utf-8")
    srv = SandboxedMCPServer(tmp_path)
    req_lines = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "read_workspace_file", "arguments": {"path": "doc.md"}}}),
        "{broken-json",
    ]
    stdin = io.StringIO("\n".join(req_lines) + "\n")
    stdout = io.StringIO()
    stderr = io.StringIO()
    written = srv.serve_forever(stdin, stdout, stderr)
    assert written == 4
    frames = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert [f["id"] for f in frames] == [1, 2, 3, None]
    assert "[mcp-stderr]" in stderr.getvalue()


def test_server_surfaces_sandbox_rejection_as_is_error_true(tmp_path: Path) -> None:
    srv = SandboxedMCPServer(tmp_path)
    resp = srv.handle_payload(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {"name": "sandbox_shell", "arguments": {"command": "cat /etc/passwd"}},
        }
    )
    assert resp is not None
    assert resp["result"]["isError"] is True
    assert "SandboxSecurityError" in resp["result"]["content"][0]["text"]


def test_server_missing_required_arg_returns_jsonrpc_invalid_params(tmp_path: Path) -> None:
    srv = SandboxedMCPServer(tmp_path)
    resp = srv.handle_payload(
        {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "sandbox_shell", "arguments": {}}}
    )
    assert resp is not None and resp["error"]["code"] == -32602


def test_server_unknown_tool_returns_method_not_found(tmp_path: Path) -> None:
    srv = SandboxedMCPServer(tmp_path)
    resp = srv.handle_payload(
        {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "nonexistent", "arguments": {}}}
    )
    assert resp is not None and resp["error"]["code"] == -32601


def test_real_subprocess_stdio_roundtrip_end_to_end(tmp_path: Path) -> None:
    (tmp_path / "readme.txt").write_text("hello mcp stdio\n", encoding="utf-8")
    target_script = _DIR / ("solution.py" if os.getenv("CS480_TEST_SOLUTION") == "1" else "starter.py")
    proc = subprocess.Popen(
        [sys.executable, str(target_script), str(tmp_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdin is not None and proc.stdout is not None
        client = LocalStdioMCPClient(proc.stdin, proc.stdout)
        init_res = client.connect()
        assert init_res["serverInfo"]["name"] == "cs480-sandboxed-mcp"

        tools = client.list_tools()
        assert {t["name"] for t in tools} == {"read_workspace_file", "sandbox_shell"}

        ok = client.call_tool("sandbox_shell", {"command": "cat readme.txt"})
        assert ok.is_error is False
        assert "hello mcp stdio" in json.loads(ok.text)["stdout"]

        blocked = client.call_tool("sandbox_shell", {"command": "cat ../../etc/passwd"})
        assert blocked.is_error is True
        assert "SandboxSecurityError" in blocked.text

        proc.stdin.close()
        stderr_out = proc.stderr.read() if proc.stderr else ""
        assert proc.wait(timeout=3) == 0
        assert stderr_out == ""
    finally:
        if proc.poll() is None:
            proc.kill()


def test_client_requires_connect_before_calls() -> None:
    client = LocalStdioMCPClient(io.StringIO(), io.StringIO())
    with pytest.raises(RuntimeError):
        client.list_tools()
    with pytest.raises(RuntimeError):
        client.call_tool("sandbox_shell", {"command": "ls"})


def test_sandbox_output_truncation_enforced(tmp_path: Path) -> None:
    (tmp_path / "big.txt").write_text("A" * 500, encoding="utf-8")
    runner = WorkspaceSandboxRunner(tmp_path, max_output_bytes=50)
    rc, out, _ = runner.run_command("cat big.txt")
    assert rc == 0
    assert len(out.encode("utf-8")) <= 50
