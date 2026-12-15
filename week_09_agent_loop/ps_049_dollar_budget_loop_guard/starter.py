"""#49 — Dollar Budget Loop Guard with Pre-Flight Check."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class PricingRates:
    """USD pricing per 1,000,000 tokens plus optional flat tool-call cost."""

    input_per_1m_usd: float
    cached_input_per_1m_usd: float
    output_per_1m_usd: float
    tool_call_usd: float = 0.0


@dataclass(frozen=True, slots=True)
class TurnUsage:
    """Observed token/tool usage for one completed step."""

    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    tool_calls: int = 0


@dataclass(frozen=True, slots=True)
class BudgetedStepResponse:
    """Simulated or live model turn output paired with exact token usage."""

    finished: bool
    answer: str
    usage: TurnUsage
    next_estimated_prompt_tokens: int = 0


class BudgetedModelProtocol(Protocol):
    """Protocol for offline/live metered agent step execution."""

    def estimate_next_turn(self, step: int) -> tuple[int, int, int]:
        """Return ``(est_input_tokens, est_cached_tokens, est_min_output_tokens)`` pre-flight."""
        ...

    def execute_turn(self, step: int) -> BudgetedStepResponse:
        """Execute turn and return response + observed usage."""
        ...


@dataclass(frozen=True, slots=True)
class DollarBudgetResult:
    """Final audit record confirming total_spent_usd <= max_budget_usd."""

    terminated_reason: Literal["completed", "budget_exceeded_preflight", "max_steps_reached"]
    final_answer: str
    steps_executed: int
    total_spent_usd: float
    max_budget_usd: float


def compute_usage_cost_usd(usage: TurnUsage, rates: PricingRates) -> float:
    """Compute exact USD cost separating uncached input, cached input, output, and tools."""
    raise NotImplementedError("Implement exact token + cached + tool cost calculation.")


def run_with_dollar_budget(
    model: BudgetedModelProtocol,
    rates: PricingRates,
    *,
    max_budget_usd: float,
    max_steps: int = 10,
) -> DollarBudgetResult:
    """Run loop with pre-flight USD check ensuring total_spent_usd never exceeds max_budget_usd."""
    raise NotImplementedError("Implement pre-flight dollar budget loop guard.")
