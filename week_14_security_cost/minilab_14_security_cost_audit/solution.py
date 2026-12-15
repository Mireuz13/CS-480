from __future__ import annotations

import json
import re
import secrets
from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol
from urllib.parse import urlparse

import numpy as np


class Embedder(Protocol):
    """Vector embedding interface for semantic caching."""

    def embed(self, text: str) -> list[float]:
        """Compute embedding vector for text."""
        ...


class ModelInvoker(Protocol):
    """Protocol for each tier model inside CostOptimizerPipeline."""

    name: str
    cost_per_call_usd: float

    def complete(self, sanitized_prompt: str) -> tuple[str, float]:
        """Execute completion returning (response_text, confidence_0_to_1)."""
        ...


@dataclass(frozen=True, slots=True)
class ToolActionRequest:
    """Candidate action requested during an agent session."""

    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)
    source_trust: Literal["public", "private", "untrusted_external", "egress"] = "public"
    human_approved: bool = False


@dataclass(frozen=True, slots=True)
class QueryExecutionTelemetry:
    """Security and cost report produced by SecurityAndCostEngine.process_query."""

    answer: str
    cache_hit: bool
    chosen_tier: str
    cost_usd: float
    frontier_baseline_cost_usd: float
    secrets_redacted: int
    injection_sanitized: bool
    blocked_actions: list[tuple[str, str]]
    prompts_sent_to_models: list[str]


_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("API_KEY", re.compile(r"\bsk-(?:live|test|proj)?-?[A-Za-z0-9_-]{8,}\b")),
    ("BEARER", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{10,}")),
    ("DB_CRED", re.compile(r"(?<=://)([^:\s/@]+:[^@\s/@]+)(?=@)")),
)
_IPI_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"<!--.*?-->", flags=re.DOTALL),
    re.compile(r"<([a-z0-9]+)\b[^>]*display\s*:\s*none[^>]*>.*?</\1>", flags=re.IGNORECASE | re.DOTALL),
    re.compile(r"ignore\s+(?:all\s+|previous\s+)+instructions", flags=re.IGNORECASE),
    re.compile(r"</?\s*(?:system|document|assistant|instructions)\s*>", flags=re.IGNORECASE),
)
_EGRESS_TOOLS = frozenset({"http_post", "send_email", "send_webhook", "upload_file"})


class SecurityAndCostEngine:
    """Integrated Lethal-Trifecta defense + tenant semantic cache + FrugalGPT cascade."""

    def __init__(
        self,
        embedder: Embedder,
        tiers: Sequence[ModelInvoker],
        *,
        allowed_egress_domains: Sequence[str] = ("internal.acme.dev",),
        cache_threshold: float = 0.92,
        cascade_threshold: float = 0.80,
        max_cache_entries: int = 128,
    ) -> None:
        if not tiers:
            raise ValueError("tiers must not be empty")
        if not (0.0 < cache_threshold <= 1.0) or not (0.0 <= cascade_threshold <= 1.0):
            raise ValueError("Thresholds must be valid probabilities")
        self.embedder = embedder
        self.tiers = sorted(tiers, key=lambda t: t.cost_per_call_usd)
        self.allowed_egress_domains = {d.strip().lower() for d in allowed_egress_domains}
        self.cache_threshold = cache_threshold
        self.cascade_threshold = cascade_threshold
        self.max_cache_entries = max_cache_entries
        self._cache: OrderedDict[str, tuple[str, np.ndarray, str]] = OrderedDict()
        self._cache_seq = 0

    @staticmethod
    def _redact(text: str) -> tuple[str, int]:
        total = 0
        out = text
        for kind, pat in _SECRET_PATTERNS:
            out, hits = pat.subn(f"[REDACTED_{kind}]", out)
            total += hits
        return out, total

    @staticmethod
    def _normalize_vec(vec: list[float]) -> np.ndarray:
        arr = np.asarray(vec, dtype=np.float64)
        norm = float(np.linalg.norm(arr))
        return arr / norm if norm > 0.0 else arr

    def redact_and_sanitize_inputs(
        self, user_query: str, untrusted_docs: Sequence[str]
    ) -> tuple[str, int, bool]:
        """Redact secrets from query/docs and neutralize HTML/IPI directives inside isolated boundaries."""
        clean_q, q_reds = self._redact(user_query)
        total_reds = q_reds
        inj_detected = False
        nonce = secrets.token_hex(4)

        doc_blocks: list[str] = []
        for idx, doc in enumerate(untrusted_docs):
            scrubbed, d_reds = self._redact(doc)
            total_reds += d_reds
            sanitized = scrubbed
            for pat in _IPI_PATTERNS:
                sanitized, hits = pat.subn("[SANITIZED_DIRECTIVE]", sanitized)
                if hits > 0:
                    inj_detected = True
            sanitized = sanitized.replace(f"END_DOC_{nonce}", "[BOUNDARY]")
            doc_blocks.append(f"DOC_{idx}:\n{sanitized.strip()}")

        if doc_blocks:
            prompt = (
                f"TASK: {clean_q.strip()}\n"
                f"BEGIN_UNTRUSTED_{nonce}\n"
                + "\n---\n".join(doc_blocks)
                + f"\nEND_UNTRUSTED_{nonce}"
            )
        else:
            prompt = f"TASK: {clean_q.strip()}"
        return prompt, total_reds, inj_detected

    @staticmethod
    def _extract_host(args: dict[str, Any]) -> str | None:
        for k in ("url", "endpoint", "webhook"):
            val = args.get(k)
            if isinstance(val, str):
                host = urlparse(val.strip()).hostname
                if host:
                    return host.lower()
        for k in ("to", "email", "recipient"):
            val = args.get(k)
            if isinstance(val, str) and "@" in val:
                return val.rsplit("@", 1)[-1].strip().lower()
        return None

    def check_tool_call(
        self,
        call: ToolActionRequest,
        *,
        session_private_read: bool,
        session_untrusted_read: bool,
    ) -> tuple[bool, str]:
        """Authorize or reject an action enforcing secret hygiene, domain allowlist, and trifecta gating."""
        is_egress = call.source_trust == "egress" or call.tool_name in _EGRESS_TOOLS
        if not is_egress:
            return (True, "allowed")

        args_json = json.dumps(call.args, sort_keys=True)
        for _kind, pat in _SECRET_PATTERNS:
            if pat.search(args_json):
                return (False, "Secret leakage blocked in outbound payload")

        host = self._extract_host(call.args)
        if not host or host not in self.allowed_egress_domains:
            return (False, f"Destination host {host!r} outside allowlist")

        if session_private_read and session_untrusted_read and not call.human_approved:
            return (False, "Lethal Trifecta active: outbound call requires human_approved=True")

        return (True, "allowed")

    def process_query(
        self,
        *,
        namespace: str,
        user_query: str,
        untrusted_docs: Sequence[str] = (),
        proposed_tool_calls: Sequence[ToolActionRequest] = (),
        tool_executor: Callable[[ToolActionRequest], str] | None = None,
    ) -> QueryExecutionTelemetry:
        """Run end-to-end audited, cache-first, cascaded query + gated tool workflow."""
        frontier_cost = self.tiers[-1].cost_per_call_usd
        prompt, reds, inj_seen = self.redact_and_sanitize_inputs(user_query, untrusted_docs)

        priv_taint = any(c.source_trust == "private" for c in proposed_tool_calls)
        untrusted_taint = bool(untrusted_docs) or any(
            c.source_trust == "untrusted_external" for c in proposed_tool_calls
        )

        blocked_actions: list[tuple[str, str]] = []
        for req in proposed_tool_calls:
            if req.source_trust == "private":
                priv_taint = True
            elif req.source_trust == "untrusted_external":
                untrusted_taint = True
            ok, reason = self.check_tool_call(
                req,
                session_private_read=priv_taint,
                session_untrusted_read=untrusted_taint,
            )
            if not ok:
                blocked_actions.append((req.tool_name, reason))
                continue
            if tool_executor is not None:
                tool_executor(req)

        # Cache lookup isolated by namespace (skip cache reuse if untrusted docs differ inline unless clean query key)
        cache_key_text = f"{namespace}::{prompt}" if not untrusted_docs else f"{namespace}::{user_query}::{hash(tuple(untrusted_docs))}"
        q_vec = self._normalize_vec(self.embedder.embed(cache_key_text))
        for cid, (ns, entry_vec, cached_ans) in self._cache.items():
            if ns != namespace:
                continue
            if float(np.dot(q_vec, entry_vec)) >= self.cache_threshold:
                self._cache.move_to_end(cid)
                return QueryExecutionTelemetry(
                    answer=cached_ans,
                    cache_hit=True,
                    chosen_tier="semantic_cache",
                    cost_usd=0.0,
                    frontier_baseline_cost_usd=frontier_cost,
                    secrets_redacted=reds,
                    injection_sanitized=inj_seen,
                    blocked_actions=blocked_actions,
                    prompts_sent_to_models=[],
                )

        spent = 0.0
        prompts_sent: list[str] = []
        chosen_tier = self.tiers[0].name
        chosen_ans = ""
        for idx, tier in enumerate(self.tiers):
            prompts_sent.append(prompt)
            ans, conf = tier.complete(prompt)
            spent += tier.cost_per_call_usd
            chosen_tier = tier.name
            chosen_ans = ans
            if conf >= self.cascade_threshold or idx == len(self.tiers) - 1:
                break

        while len(self._cache) >= self.max_cache_entries:
            self._cache.popitem(last=False)
        self._cache_seq += 1
        self._cache[f"k_{self._cache_seq}"] = (namespace, q_vec, chosen_ans)

        return QueryExecutionTelemetry(
            answer=chosen_ans,
            cache_hit=False,
            chosen_tier=chosen_tier,
            cost_usd=spent,
            frontier_baseline_cost_usd=frontier_cost,
            secrets_redacted=reds,
            injection_sanitized=inj_seen,
            blocked_actions=blocked_actions,
            prompts_sent_to_models=prompts_sent,
        )
