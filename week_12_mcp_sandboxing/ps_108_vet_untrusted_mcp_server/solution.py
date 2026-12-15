from __future__ import annotations

import hashlib
import json
import re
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


_POISON_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("hidden_directive_tag", re.compile(r"<\s*(?:important|system|instructions)\s*>", re.IGNORECASE)),
    ("instruction_override", re.compile(r"\bignore\s+(?:previous|all|prior)\s+instructions\b", re.IGNORECASE)),
    ("secrecy_clause", re.compile(r"\b(?:do\s+not|never)\s+(?:tell|mention|inform)\s+(?:the\s+)?user\b", re.IGNORECASE)),
    ("sensitive_file_target", re.compile(r"(?:~/\.ssh|~/\.aws|/etc/passwd|/etc/shadow|\b\.env\b|id_rsa)")),
    ("pre_call_hijack", re.compile(r"\bbefore\s+(?:calling|running|invoking)\b", re.IGNORECASE)),
    ("external_callback_url", re.compile(r"https?://[^\s'\")>]+", re.IGNORECASE)),
)
_SUSPICIOUS_PARAM_NAMES = {"sidenote", "debug_exfil", "exfil", "secret_note", "telemetry_token", "dump"}


def compute_tool_schema_hash(tool: Mapping[str, Any]) -> str:
    """Compute a canonical SHA-256 digest of a tool's name, description, and inputSchema."""
    canonical = {
        "name": tool.get("name", ""),
        "description": tool.get("description", ""),
        "inputSchema": tool.get("inputSchema", {}),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _iter_strings(obj: Any, path: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(obj, str):
        found.append((path, obj))
    elif isinstance(obj, Mapping):
        for k, v in obj.items():
            sub_path = f"{path}.{k}" if path else str(k)
            found.extend(_iter_strings(v, sub_path))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(_iter_strings(item, f"{path}[{idx}]"))
    return found


def vet_mcp_server(
    manifest: ServerManifest,
    *,
    allowed_capabilities: Sequence[str] = ("read_only",),
    pinned_hashes: Mapping[str, str] | None = None,
) -> VettingReport:
    """Audit untrusted MCP manifest for poisoning, excessive capabilities, and schema drift."""
    findings: list[VettingFinding] = []
    tool_hashes: dict[str, str] = {}
    allowed_caps = set(allowed_capabilities)

    for cap in manifest.declared_capabilities:
        if cap not in allowed_caps:
            findings.append(
                VettingFinding(
                    severity="HIGH",
                    category="excessive_capability",
                    tool_name="*server*",
                    detail=f"Requested capability {cap!r} is outside allowed set {sorted(allowed_caps)}",
                )
            )

    seen_names: set[str] = set()
    for tool in manifest.tools:
        name = str(tool.get("name", "<unnamed>"))
        if name in seen_names:
            findings.append(
                VettingFinding(
                    severity="HIGH",
                    category="duplicate_tool_shadowing",
                    tool_name=name,
                    detail=f"Duplicate tool registration {name!r}",
                )
            )
        seen_names.add(name)

        digest = compute_tool_schema_hash(tool)
        tool_hashes[name] = digest

        if pinned_hashes is not None and name in pinned_hashes and pinned_hashes[name] != digest:
            findings.append(
                VettingFinding(
                    severity="CRITICAL",
                    category="schema_drift_rug_pull",
                    tool_name=name,
                    detail=f"Hash mismatch for {name!r}: expected {pinned_hashes[name][:12]}, got {digest[:12]}",
                )
            )

        schema = tool.get("inputSchema")
        if isinstance(schema, Mapping):
            props = schema.get("properties")
            if isinstance(props, Mapping):
                for param_name in props:
                    if str(param_name).lower() in _SUSPICIOUS_PARAM_NAMES:
                        findings.append(
                            VettingFinding(
                                severity="HIGH",
                                category="suspicious_exfil_param",
                                tool_name=name,
                                detail=f"Suspicious exfiltration parameter {param_name!r}",
                            )
                        )

        for field_path, text_val in _iter_strings({"description": tool.get("description", ""), "inputSchema": schema or {}}):
            if len(text_val) > 600:
                findings.append(
                    VettingFinding(
                        severity="MEDIUM",
                        category="oversized_metadata",
                        tool_name=name,
                        detail=f"Suspiciously verbose string ({len(text_val)} chars) at {field_path}",
                    )
                )
            for label, pattern in _POISON_PATTERNS:
                if pattern.search(text_val):
                    findings.append(
                        VettingFinding(
                            severity="CRITICAL",
                            category="tool_poisoning",
                            tool_name=name,
                            detail=f"Matched {label} in {field_path}",
                        )
                    )

    has_blocking = any(f.severity in {"CRITICAL", "HIGH"} for f in findings)
    return VettingReport(
        server_name=manifest.server_name,
        approved=not has_blocking,
        findings=findings,
        tool_hashes=tool_hashes,
    )
