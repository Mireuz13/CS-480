from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class TTLFinding:
    """Resolved production sign-in session TTL and exact source provenance."""

    ttl_seconds: int
    source_file: str
    evidence_line: str


class WorkspaceSearchTools(Protocol):
    """Read-only repository search primitives available to the search agent."""

    def list_files(self) -> list[str]:
        """List relative paths of all non-hidden/text config and source files."""
        ...

    def read_file(self, rel_path: str) -> str:
        """Read full contents of a repository file."""
        ...

    def grep_text(self, query: str) -> list[tuple[str, int, str]]:
        """Case-insensitive substring search returning (rel_path, line_no, line_text)."""
        ...


class DiskSearchTools:
    """Offline deterministic implementation backed by a temporary workspace directory."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.queries_made: list[str] = []

    def list_files(self) -> list[str]:
        """Return sorted relative file paths inside root."""
        return sorted(
            str(p.relative_to(self.root))
            for p in self.root.rglob("*")
            if p.is_file()
        )

    def read_file(self, rel_path: str) -> str:
        """Read file relative to root."""
        target = (self.root / rel_path).resolve()
        target.relative_to(self.root)
        return target.read_text(encoding="utf-8")

    def grep_text(self, query: str) -> list[tuple[str, int, str]]:
        """Record search query and return matching (path, 1-based line_no, text) tuples."""
        self.queries_made.append(query)
        needle = query.lower()
        hits: list[tuple[str, int, str]] = []
        for rel in self.list_files():
            for idx, line in enumerate(self.read_file(rel).splitlines(), start=1):
                if needle in line.lower():
                    hits.append((rel, idx, line))
        return hits


_DURATION_RE = re.compile(r"^\s*['\"]?(\d+)\s*([smhd]?)\s*['\"]?\s*$")
_ASSIGN_RE = re.compile(
    r"""(?i)\b(?:signin_?session_?ttl(?:_seconds)?|signin_?ttl(?:_seconds)?)\b\s*[:=]\s*['"]?(\d+\s*[smhd]?)['"]?"""
)
_GETENV_DEFAULT_RE = re.compile(
    r"""(?i)os\.getenv\(\s*['"](?:SIGNIN_SESSION_TTL|SIGNIN_TTL)(?:_SECONDS)?['"]\s*,\s*['"]?(\d+\s*[smhd]?)['"]?\s*\)"""
)


def parse_duration_to_seconds(raw_value: str) -> int:
    """Parse integer seconds or duration suffix ('15m', '2h', '900s') into seconds."""
    match = _DURATION_RE.match(raw_value.lower())
    if not match:
        raise ValueError(f"Unsupported TTL duration format: {raw_value!r}")
    amount = int(match.group(1))
    unit = match.group(2) or "s"
    multiplier = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
    return amount * multiplier


def _strip_inline_comment(line: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch == "#" or line[idx : idx + 2] == "//":
                return line[:idx].rstrip()
    return line


def _path_env_priority(rel_path: str) -> int | None:
    lower = rel_path.lower()
    if any(tok in lower for tok in ("staging", "stage", "dev", "local", "test", "example", "sample")):
        return None
    if any(tok in lower for tok in ("prod", "production")):
        return 3
    if any(lower.endswith(ext) for ext in (".yaml", ".yml", ".toml", ".env", ".json", ".ini")):
        return 1
    return 2


def find_prod_signin_ttl(tools: WorkspaceSearchTools) -> TTLFinding:
    """Search repository files for active production sign-in TTL avoiding dev/staging decoys."""
    hits = tools.grep_text("signin")
    seen_paths = sorted({path for path, _, _ in hits})

    candidates: list[tuple[int, str, TTLFinding]] = []
    for rel_path in seen_paths:
        priority = _path_env_priority(rel_path)
        if priority is None:
            continue
        content = tools.read_file(rel_path)
        for raw_line in content.splitlines():
            clean_line = _strip_inline_comment(raw_line).strip()
            if not clean_line:
                continue
            m = _ASSIGN_RE.search(clean_line)
            if m:
                sec = parse_duration_to_seconds(m.group(1))
                candidates.append(
                    (
                        priority,
                        rel_path,
                        TTLFinding(ttl_seconds=sec, source_file=rel_path, evidence_line=clean_line),
                    )
                )
                continue
            g = _GETENV_DEFAULT_RE.search(clean_line)
            if g:
                sec = parse_duration_to_seconds(g.group(1))
                # Code fallback has lowest precedence (0) unless no prod config overrides it.
                candidates.append(
                    (
                        0,
                        rel_path,
                        TTLFinding(ttl_seconds=sec, source_file=rel_path, evidence_line=clean_line),
                    )
                )

    if not candidates:
        raise ValueError("No active production sign-in TTL setting found")

    best_priority = max(p for p, _, _ in candidates)
    top_findings = [finding for p, _, finding in candidates if p == best_priority]
    unique_ttls = {f.ttl_seconds for f in top_findings}
    if len(unique_ttls) > 1:
        raise ValueError(f"Ambiguous production sign-in TTL values found: {sorted(unique_ttls)}")
    return top_findings[0]
