from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RedactionResult:
    """Sanitized payload plus audit count and opaque local-only token vault."""

    sanitized: Any
    secrets_redacted: int
    placeholder_map: dict[str, str]


_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "PRIVATE_KEY",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            flags=re.DOTALL,
        ),
    ),
    ("AWS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|github_pat)_[A-Za-z0-9_]{12,}\b")),
    ("API_KEY", re.compile(r"\bsk-(?:live|test|proj)?-?[A-Za-z0-9_-]{8,}\b")),
    ("BEARER_TOKEN", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{10,}")),
    ("DB_URI_CRED", re.compile(r"(?<=://)([^:\s/@]+:[^@\s/@]+)(?=@)")),
)


class SecretRedactor:
    """Deterministic pre-LLM secret scrubber with reversible local-only vault."""

    def _scrub_with_state(
        self,
        text: str,
        reverse_lookup: dict[str, str],
        forward_map: dict[str, str],
        counters: dict[str, int],
    ) -> tuple[str, int]:
        redactions = 0
        out = text
        for kind, pattern in _RULES:
            def _repl(match: re.Match[str], sec_kind: str = kind) -> str:
                nonlocal redactions
                secret = match.group(0)
                if secret in reverse_lookup:
                    placeholder = reverse_lookup[secret]
                else:
                    counters[sec_kind] = counters.get(sec_kind, 0) + 1
                    placeholder = f"[REDACTED_{sec_kind}_{counters[sec_kind]}]"
                    reverse_lookup[secret] = placeholder
                    forward_map[placeholder] = secret
                redactions += 1
                return placeholder

            out = pattern.sub(_repl, out)
        return out, redactions

    def _walk(
        self,
        obj: Any,
        reverse_lookup: dict[str, str],
        forward_map: dict[str, str],
        counters: dict[str, int],
    ) -> tuple[Any, int]:
        if isinstance(obj, str):
            return self._scrub_with_state(obj, reverse_lookup, forward_map, counters)
        if isinstance(obj, Mapping):
            total = 0
            clean_dict: dict[Any, Any] = {}
            for k, v in obj.items():
                cv, cnt = self._walk(v, reverse_lookup, forward_map, counters)
                clean_dict[k] = cv
                total += cnt
            return clean_dict, total
        if isinstance(obj, list):
            total = 0
            clean_list: list[Any] = []
            for item in obj:
                ci, cnt = self._walk(item, reverse_lookup, forward_map, counters)
                clean_list.append(ci)
                total += cnt
            return clean_list, total
        if isinstance(obj, tuple):
            total = 0
            items: list[Any] = []
            for item in obj:
                ci, cnt = self._walk(item, reverse_lookup, forward_map, counters)
                items.append(ci)
                total += cnt
            return tuple(items), total
        return obj, 0

    def redact_text(self, text: str) -> RedactionResult:
        """Scrub secrets from a string before sending it to an LLM API."""
        rev: dict[str, str] = {}
        fwd: dict[str, str] = {}
        cnts: dict[str, int] = {}
        cleaned, total = self._scrub_with_state(text, rev, fwd, cnts)
        return RedactionResult(sanitized=cleaned, secrets_redacted=total, placeholder_map=fwd)

    def redact_payload(self, payload: Any) -> RedactionResult:
        """Recursively scrub secrets inside nested dicts, lists, tuples, and strings."""
        rev: dict[str, str] = {}
        fwd: dict[str, str] = {}
        cnts: dict[str, int] = {}
        cleaned, total = self._walk(payload, rev, fwd, cnts)
        return RedactionResult(sanitized=cleaned, secrets_redacted=total, placeholder_map=fwd)

    @staticmethod
    def restore_local(text: str, placeholder_map: dict[str, str]) -> str:
        """Restore redacted secrets ONLY in trusted local execution boundaries."""
        restored = text
        for placeholder, secret in placeholder_map.items():
            restored = restored.replace(placeholder, secret)
        return restored
