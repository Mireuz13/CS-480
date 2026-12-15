"""#49 — Dollar Budget Loop Guard with Pre-Flight Check solution."""

from __future__ import annotations

import math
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


def _check_non_neg_int(val: int, name: str) -> None:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"{name} must be a non-negative integer, got {val!r}")


def _check_non_neg_float(val: float, name: str) -> None:
    if isinstance(val, bool) or not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be finite non-negative float, got {val!r}")


def compute_usage_cost_usd(usage: TurnUsage, rates: PricingRates) -> float:
    """Compute exact USD cost separating uncached input, cached input, output, and tools."""
    _check_non_neg_int(usage.input_tokens, "input_tokens")
    _check_non_neg_int(usage.cached_input_tokens, "cached_input_tokens")
    _check_non_neg_int(usage.output_tokens, "output_tokens")
    _check_non_neg_int(usage.tool_calls, "tool_calls")
    if usage.cached_input_tokens > usage.input_tokens:
        raise ValueError("cached_input_tokens cannot exceed input_tokens")

    _check_non_neg_float(rates.input_per_1m_usd, "input_per_1m_usd")
    _check_non_neg_float(rates.cached_input_per_1m_usd, "cached_input_per_1m_usd")
    _check_non_neg_float(rates.output_per_1m_usd, "output_per_1m_usd")
    _check_non_neg_float(rates.tool_call_usd, "tool_call_usd")

    uncached_input = usage.input_tokens - usage.cached_input_tokens
    token_cost = (
        uncached_input * rates.input_per_1m_usd
        + usage.cached_input_tokens * rates.cached_input_per_1m_usd
        + usage.output_tokens * rates.output_per_1m_usd
    ) / 1_000_000.0
    return float(token_cost + usage.tool_calls * rates.tool_call_usd)


def run_with_dollar_budget(
    model: BudgetedModelProtocol,
    rates: PricingRates,
    *,
    max_budget_usd: float,
    max_steps: int = 10,
) -> DollarBudgetResult:
    """Run loop with pre-flight USD check ensuring total_spent_usd never exceeds max_budget_usd."""
    _check_non_neg_float(max_budget_usd, "max_budget_usd")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError("max_steps must be positive int")

    spent = 0.0
    executed = 0

    for step in range(1, max_steps + 1):
        est_in, est_cached, est_out = model.estimate_next_turn(step)
        est_cost = compute_usage_cost_usd(
            TurnUsage(est_in, est_cached, est_out, 0),
            rates,
        )
        if spent + est_cost > max_budget_usd + 1e-12:
            return DollarBudgetResult(
                terminated_reason="budget_exceeded_preflight",
                final_answer=(
                    f"Stopped pre-flight before step {step}: est ${est_cost:.4f} would "
                    f"exceed budget ${max_budget_usd:.4f} (spent=${spent:.4f})."
                ),
                steps_executed=executed,
                total_spent_usd=spent,
                max_budget_usd=max_budget_usd,
            )

        resp = model.execute_turn(step)
        actual_cost = compute_usage_cost_usd(resp.usage, rates)
        spent += actual_cost
        executed += 1

        if resp.finished:
            return DollarBudgetResult(
                terminated_reason="completed",
                final_answer=resp.answer.strip(),
                steps_executed=executed,
                total_spent_usd=spent,
                max_budget_usd=max_budget_usd,
            )

    return DollarBudgetResult(
        terminated_reason="max_steps_reached",
        final_answer="Reached max_steps inside budget.",
        steps_executed=executed,
        total_spent_usd=spent,
        max_budget_usd=max_budget_usd,
    )
