from __future__ import annotations

from collections.abc import Sequence

DEFAULT_SUPPORTED_VERSIONS: tuple[str, ...] = ("2025-03-26", "2024-11-05")


def handle_handshake_line(
    raw_line: str,
    server_name: str,
    server_version: str,
    *,
    supported_versions: Sequence[str] = DEFAULT_SUPPORTED_VERSIONS,
) -> str | None:
    """Process one JSON-RPC MCP initialize/notification line and return JSON line or None."""
    raise NotImplementedError("Implement MCP JSON-RPC initialize handshake responder.")
