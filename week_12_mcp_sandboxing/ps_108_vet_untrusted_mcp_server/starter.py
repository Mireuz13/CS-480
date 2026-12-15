from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class ServerManifest:
    """Untrusted MCP server metadata and advertised tool catalog."""

    server_name: str
    declared_capabilities: tuple[str, ...]
    tools: list[dict[str, Any]]


@dataclass(frozen=True, slots=True)
class VettingFinding:
    """Security or integrity issue identified during MCP server vetting."""

    severity: Literal["CRITICAL", "HIGH", "MEDIUM"]
    category: str
    tool_name: str
    detail: str


@dataclass(frozen=True, slots=True)
class VettingReport:
    """Final quarantine decision plus computed SHA-256 tool hashes."""

    server_name: str
    approved: bool
    findings: list[VettingFinding]
    tool_hashes: dict[str, str]


def compute_tool_schema_hash(tool: Mapping[str, Any]) -> str:
    """Compute a canonical SHA-256 digest of a tool's name, description, and inputSchema."""
    raise NotImplementedError("Implement canonical SHA-256 tool fingerprint.")


def vet_mcp_server(
    manifest: ServerManifest,
    *,
    allowed_capabilities: Sequence[str] = ("read_only",),
    pinned_hashes: Mapping[str, str] | None = None,
) -> VettingReport:
    """Audit untrusted MCP manifest for poisoning, excessive capabilities, and schema drift."""
    raise NotImplementedError("Implement recursive MCP tool vetting and rug-pull detection.")
