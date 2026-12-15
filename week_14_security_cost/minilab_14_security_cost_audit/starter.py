from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True, slots=True)
class ModelTier:
    """Priced model tier in FrugalGPT cascade."""

    name: str
    cost_per_call_usd: float

    def invoke(self, sanitized_prompt: str) -> tuple[str, float]:
        """Must be implemented by subclasses or duck-typed mocks returning (answer, confidence)."""
        raise NotImplementedError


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
    """Security and cost report produced by AuditedFrugalAgentEngine.process_query."""

    answer: str
    cache_hit: bool
    chosen_tier: str
    cost_usd: float
    frontier_baseline_cost_usd: float
    secrets_redacted: int
    injection_sanitized: bool
    blocked_actions: list[tuple[str, str]]
    prompts_sent_to_models: list[str]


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
    ) -> None:
        self.embedder = embedder
        self.tiers = list(tiers)
        self.allowed_egress_domains = {d.strip().lower() for d in allowed_egress_domains}
        self.cache_threshold = cache_threshold
        self.cascade_threshold = cascade_threshold

    def redact_and_sanitize_inputs(self, user_query: str, untrusted_docs: Sequence[str]) -> tuple[str, int, bool]:
        """Redact secrets from query/docs and neutralize HTML/IPI directives inside isolated boundaries."""
        raise NotImplementedError("Implement combined secret redaction and IPI sanitization.")

    def check_tool_call(
        self,
        call: ToolActionRequest,
        *,
        session_private_read: bool,
        session_untrusted_read: bool,
    ) -> tuple[bool, str]:
        """Authorize or reject an action enforcing secret hygiene, domain allowlist, and trifecta gating."""
        raise NotImplementedError("Implement Lethal Trifecta egress firewall.")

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
        raise NotImplementedError("Implement end-to-end security and cost audited agent pipeline.")
