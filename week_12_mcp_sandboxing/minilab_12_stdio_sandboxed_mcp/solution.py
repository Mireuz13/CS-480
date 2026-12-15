from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

_METACHAR_RE = re.compile(r"[;&|`$><\r\n\x00]")
_BLOCKED_FLAGS = frozenset({"-exec", "-execdir", "-ok", "-delete"})


class SandboxSecurityError(PermissionError):
    """Raised when a command violates shell sandbox allowlist or confinement."""


@dataclass(frozen=True, slots=True)
class ToolResponse:
    """Normalized MCP client result returned by LocalStdioMCPClient.call_tool."""

    text: str
    is_error: bool


class WorkspaceSandboxRunner:
    """Confined command and read-only file executor restricted to workspace_root."""

    DEFAULT_COMMANDS: frozenset[str] = frozenset({"ls", "cat", "head", "tail", "wc", "pwd"})

    def __init__(
        self,
        workspace_root: Path,
        *,
        allowed_commands: Iterable[str] = DEFAULT_COMMANDS,
        max_output_bytes: int = 4096,
        timeout_seconds: float = 2.0,
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.allowed_commands = frozenset(allowed_commands)
        self.max_output_bytes = max_output_bytes
        self.timeout_seconds = timeout_seconds

    def _confine(self, raw_path: str) -> Path:
        if not raw_path or not raw_path.strip():
            raise SandboxSecurityError("Empty path not allowed")
        cand = Path(raw_path)
        if cand.is_absolute():
            raise SandboxSecurityError(f"Absolute path forbidden: {raw_path!r}")
        resolved = (self.workspace_root / cand).resolve()
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError as exc:
            raise SandboxSecurityError(f"Path escapes sandbox root: {raw_path!r}") from exc
        return resolved

    def _validate(self, command: str) -> list[str]:
        if not command or not command.strip():
            raise SandboxSecurityError("Empty command is not allowed")
        if _METACHAR_RE.search(command):
            raise SandboxSecurityError("Shell metacharacters are forbidden")
        try:
            argv = shlex.split(command)
        except ValueError as exc:
            raise SandboxSecurityError(f"Malformed command quotes: {exc}") from exc
        if not argv:
            raise SandboxSecurityError("Empty argv")
        binary = argv[0]
        if "/" in binary or "\\" in binary or binary not in self.allowed_commands:
            raise SandboxSecurityError(f"Command {binary!r} not allowed")

        expect_num = False
        for token in argv[1:]:
            if token.startswith("-"):
                flag = token.split("=", 1)[0]
                if flag in _BLOCKED_FLAGS:
                    raise SandboxSecurityError(f"Dangerous flag {flag!r} blocked")
                expect_num = flag in {"-n", "-c"}
                continue
            if expect_num:
                expect_num = False
                continue
            self._confine(token)
        return argv

    def run_command(self, command: str) -> tuple[int, str, str]:
        """Validate and run allowlisted command cleanly inside workspace_root."""
        argv = self._validate(command)
        proc = subprocess.run(
            argv,
            shell=False,
            cwd=self.workspace_root,
            env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C"},
            capture_output=True,
            timeout=self.timeout_seconds,
            check=False,
        )
        out = proc.stdout[: self.max_output_bytes].decode("utf-8", errors="replace")
        err = proc.stderr[: self.max_output_bytes].decode("utf-8", errors="replace")
        return (proc.returncode, out, err)

    def read_file(self, relative_path: str) -> str:
        """Read a UTF-8 file confined inside workspace_root."""
        target = self._confine(relative_path)
        if not target.is_file():
            raise FileNotFoundError(relative_path)
        return target.read_bytes()[: self.max_output_bytes].decode("utf-8", errors="replace")


class SandboxedMCPServer:
    """Line-delimited JSON-RPC 2.0 MCP server exposing confined workspace tools."""

    def __init__(
        self,
        workspace_root: Path,
        *,
        allowed_commands: Iterable[str] = WorkspaceSandboxRunner.DEFAULT_COMMANDS,
        server_name: str = "cs480-sandboxed-mcp",
        version: str = "1.0.0",
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.server_name = server_name
        self.version = version
        self.runner = WorkspaceSandboxRunner(self.workspace_root, allowed_commands=allowed_commands)
        self.initialized = False

    def _tool_specs(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "read_workspace_file",
                "description": "Read a text file inside the sandboxed workspace root.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                },
            },
            {
                "name": "sandbox_shell",
                "description": (
                    f"Run an allowlisted read-only command ({', '.join(sorted(self.runner.allowed_commands))}) "
                    "confined inside workspace."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {"command": {"type": "string"}},
                    "required": ["command"],
                },
            },
        ]

    @staticmethod
    def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    def handle_payload(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Process one decoded JSON-RPC message; return None for notifications."""
        has_id = "id" in msg
        req_id = msg.get("id")
        method = msg.get("method")
        if msg.get("jsonrpc") != "2.0" or not isinstance(method, str) or not method:
            return None if not has_id else self._error(req_id, -32600, "Invalid Request")

        if not has_id:
            if method == "notifications/initialized":
                self.initialized = True
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": self.server_name, "version": self.version},
                },
            }
        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": self._tool_specs()}}
        if method == "tools/call":
            params = msg.get("params") or {}
            name = params.get("name")
            args = params.get("arguments") or {}
            if not isinstance(name, str) or not isinstance(args, dict):
                return self._error(req_id, -32602, "Invalid params")
            try:
                if name == "sandbox_shell":
                    if "command" not in args:
                        return self._error(req_id, -32602, "Missing required argument: command")
                    rc, out, err = self.runner.run_command(str(args["command"]))
                    body = json.dumps({"exit_code": rc, "stdout": out, "stderr": err})
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": body}], "isError": rc != 0},
                    }
                if name == "read_workspace_file":
                    if "path" not in args:
                        return self._error(req_id, -32602, "Missing required argument: path")
                    content = self.runner.read_file(str(args["path"]))
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": content}], "isError": False},
                    }
                return self._error(req_id, -32601, f"Unknown tool: {name}")
            except (SandboxSecurityError, FileNotFoundError, subprocess.TimeoutExpired, ValueError) as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                        "isError": True,
                    },
                }

        return self._error(req_id, -32601, f"Method not found: {method}")

    def serve_forever(self, stdin: TextIO, stdout: TextIO, stderr: TextIO | None = None) -> int:
        """Serve NDJSON requests cleanly on stdout while routing diagnostics only to stderr."""
        count = 0
        for line in stdin:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                decoded = json.loads(stripped)
            except json.JSONDecodeError as exc:
                if stderr is not None:
                    stderr.write(f"[mcp-stderr] bad JSON ignored: {exc}\n")
                    stderr.flush()
                resp: dict[str, Any] | None = self._error(None, -32700, "Parse error")
            else:
                resp = (
                    self.handle_payload(decoded)
                    if isinstance(decoded, dict)
                    else self._error(None, -32600, "Invalid Request")
                )
            if resp is not None:
                stdout.write(json.dumps(resp) + "\n")
                stdout.flush()
                count += 1
        return count


class LocalStdioMCPClient:
    """MCP client communicating over connected NDJSON text streams."""

    def __init__(self, to_server: TextIO, from_server: TextIO) -> None:
        self._to_server = to_server
        self._from_server = from_server
        self.connected = False
        self.tools: dict[str, dict[str, Any]] = {}
        self._next_id = 1

    def _rpc(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        frame: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            frame["params"] = params
        self._to_server.write(json.dumps(frame) + "\n")
        self._to_server.flush()
        raw = self._from_server.readline()
        if not raw:
            raise EOFError("MCP server closed stream before replying")
        resp = json.loads(raw)
        if resp.get("id") != req_id:
            raise RuntimeError(f"Mismatched id: expected {req_id}, got {resp.get('id')}")
        if "error" in resp:
            err = resp["error"]
            raise RuntimeError(f"RPC error {err.get('code')}: {err.get('message')}")
        return dict(resp.get("result", {}))

    def connect(self) -> dict[str, Any]:
        """Perform initialize + notifications/initialized handshake."""
        res = self._rpc("initialize", {"protocolVersion": "2025-03-26", "clientInfo": {"name": "minilab12"}})
        self._to_server.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self._to_server.flush()
        self.connected = True
        return res

    def list_tools(self) -> list[dict[str, Any]]:
        """Discover and cache tools from server."""
        if not self.connected:
            raise RuntimeError("Client not connected")
        res = self._rpc("tools/list")
        tools = list(res.get("tools", []))
        self.tools = {t["name"]: t for t in tools}
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolResponse:
        """Invoke a discovered MCP tool and return ToolResponse."""
        if not self.connected:
            raise RuntimeError("Client not connected")
        res = self._rpc("tools/call", {"name": name, "arguments": arguments})
        items = res.get("content", [])
        text = "\n".join(str(x.get("text", "")) for x in items if isinstance(x, dict))
        return ToolResponse(text=text, is_error=bool(res.get("isError", False)))


if __name__ == "__main__" and len(sys.argv) >= 2:
    workspace = Path(sys.argv[1])
    srv = SandboxedMCPServer(workspace)
    srv.serve_forever(sys.stdin, sys.stdout, sys.stderr)
