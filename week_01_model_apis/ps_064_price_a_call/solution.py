"""Solución de referencia para #64: Price a Call."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

_TOKENS_PER_MILLION = Decimal("1000000")
_ZERO = Decimal("0")


@dataclass(frozen=True, slots=True)
class ModelPricing:
    """Tarifas en USD por cada 1,000,000 de tokens para un modelo."""

    input_per_1m: Decimal
    cached_input_per_1m: Decimal
    output_per_1m: Decimal
    reasoning_per_1m: Decimal

    def __post_init__(self) -> None:
        for field_name in (
            "input_per_1m",
            "cached_input_per_1m",
            "output_per_1m",
            "reasoning_per_1m",
        ):
            rate = getattr(self, field_name)
            if not isinstance(rate, Decimal) or not rate.is_finite() or rate < _ZERO:
                raise ValueError(f"`{field_name}` must be a finite non-negative Decimal.")


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Uso normalizado de tokens de una llamada al modelo (`cached_input_tokens <= input_tokens`)."""

    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0

    def __post_init__(self) -> None:
        for field_name in (
            "input_tokens",
            "cached_input_tokens",
            "output_tokens",
            "reasoning_tokens",
        ):
            val = getattr(self, field_name)
            if isinstance(val, bool) or not isinstance(val, int) or val < 0:
                raise ValueError(f"`{field_name}` must be a non-negative integer.")
        if self.cached_input_tokens > self.input_tokens:
            raise ValueError(
                "`cached_input_tokens` cannot exceed `input_tokens` "
                "(input_tokens already includes cached tokens)."
            )


@dataclass(frozen=True, slots=True)
class CallCostBreakdown:
    """Desglose exacto en USD (Decimal) del costo de una llamada al LLM."""

    model: str
    uncached_input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    uncached_input_cost: Decimal
    cached_input_cost: Decimal
    output_cost: Decimal
    reasoning_cost: Decimal
    total_cost: Decimal
    cache_savings: Decimal


DEFAULT_PRICING_TABLE: dict[str, ModelPricing] = {
    "gpt-4o-mini": ModelPricing(
        input_per_1m=Decimal("0.15"),
        cached_input_per_1m=Decimal("0.075"),
        output_per_1m=Decimal("0.60"),
        reasoning_per_1m=Decimal("0.60"),
    ),
    "gpt-4o": ModelPricing(
        input_per_1m=Decimal("2.50"),
        cached_input_per_1m=Decimal("1.25"),
        output_per_1m=Decimal("10.00"),
        reasoning_per_1m=Decimal("10.00"),
    ),
    "o3-mini": ModelPricing(
        input_per_1m=Decimal("1.10"),
        cached_input_per_1m=Decimal("0.55"),
        output_per_1m=Decimal("4.40"),
        reasoning_per_1m=Decimal("4.40"),
    ),
    "claude-3-5-sonnet": ModelPricing(
        input_per_1m=Decimal("3.00"),
        cached_input_per_1m=Decimal("0.30"),
        output_per_1m=Decimal("15.00"),
        reasoning_per_1m=Decimal("15.00"),
    ),
    "gemini-2.5-flash": ModelPricing(
        input_per_1m=Decimal("0.15"),
        cached_input_per_1m=Decimal("0.0375"),
        output_per_1m=Decimal("0.60"),
        reasoning_per_1m=Decimal("3.50"),
    ),
}


def _extract_int(value: Any, *, field_name: str) -> int:
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"`{field_name}` must be an integer, got {type(value).__name__}.")
    return value


def normalize_usage(usage: TokenUsage | Mapping[str, Any]) -> TokenUsage:
    """Convierte un `TokenUsage` o diccionario de uso (plano o estilo OpenAI) a `TokenUsage`."""
    if isinstance(usage, TokenUsage):
        return usage
    if not isinstance(usage, Mapping):
        raise ValueError("`usage` must be a TokenUsage or a mapping.")

    prompt_details_raw = usage.get("prompt_tokens_details")
    prompt_details = prompt_details_raw if isinstance(prompt_details_raw, Mapping) else {}
    completion_details_raw = usage.get("completion_tokens_details")
    completion_details = (
        completion_details_raw if isinstance(completion_details_raw, Mapping) else {}
    )

    raw_input = usage.get("input_tokens", usage.get("prompt_tokens", 0))
    raw_cached = usage.get(
        "cached_input_tokens",
        usage.get("cached_tokens", prompt_details.get("cached_tokens", 0)),
    )
    raw_output = usage.get("output_tokens", usage.get("completion_tokens", 0))
    raw_reasoning = usage.get(
        "reasoning_tokens",
        completion_details.get("reasoning_tokens", 0),
    )

    return TokenUsage(
        input_tokens=_extract_int(raw_input, field_name="input_tokens"),
        cached_input_tokens=_extract_int(raw_cached, field_name="cached_input_tokens"),
        output_tokens=_extract_int(raw_output, field_name="output_tokens"),
        reasoning_tokens=_extract_int(raw_reasoning, field_name="reasoning_tokens"),
    )


def _compute_token_cost(tokens: int, rate_per_1m: Decimal) -> Decimal:
    return (Decimal(tokens) * rate_per_1m) / _TOKENS_PER_MILLION


def price_model_call(
    usage: TokenUsage | Mapping[str, Any],
    model: str,
    pricing_table: Mapping[str, ModelPricing] | None = None,
) -> CallCostBreakdown:
    """Calcula el costo exacto con `Decimal` sin cobrar dos veces `cached_input_tokens`."""
    table = DEFAULT_PRICING_TABLE if pricing_table is None else pricing_table
    if model not in table:
        raise KeyError(f"Model {model!r} not found in pricing table.")

    pricing = table[model]
    normalized = normalize_usage(usage)

    uncached_input_tokens = normalized.input_tokens - normalized.cached_input_tokens
    uncached_cost = _compute_token_cost(uncached_input_tokens, pricing.input_per_1m)
    cached_cost = _compute_token_cost(normalized.cached_input_tokens, pricing.cached_input_per_1m)
    output_cost = _compute_token_cost(normalized.output_tokens, pricing.output_per_1m)
    reasoning_cost = _compute_token_cost(normalized.reasoning_tokens, pricing.reasoning_per_1m)
    total_cost = uncached_cost + cached_cost + output_cost + reasoning_cost

    full_price_for_cached = _compute_token_cost(
        normalized.cached_input_tokens,
        pricing.input_per_1m,
    )
    cache_savings = full_price_for_cached - cached_cost

    return CallCostBreakdown(
        model=model,
        uncached_input_tokens=uncached_input_tokens,
        cached_input_tokens=normalized.cached_input_tokens,
        output_tokens=normalized.output_tokens,
        reasoning_tokens=normalized.reasoning_tokens,
        uncached_input_cost=uncached_cost,
        cached_input_cost=cached_cost,
        output_cost=output_cost,
        reasoning_cost=reasoning_cost,
        total_cost=total_cost,
        cache_savings=cache_savings,
    )


class CostTracker:
    """Acumulador de costos, ahorro por caché y presupuesto para una sesión de agente."""

    def __init__(
        self,
        pricing_table: Mapping[str, ModelPricing] | None = None,
        *,
        budget_usd: Decimal | None = None,
    ) -> None:
        if budget_usd is not None and (
            not isinstance(budget_usd, Decimal)
            or not budget_usd.is_finite()
            or budget_usd < _ZERO
        ):
            raise ValueError("`budget_usd` must be a finite non-negative Decimal or None.")

        self._pricing_table = DEFAULT_PRICING_TABLE if pricing_table is None else pricing_table
        self._budget_usd = budget_usd
        self._calls: list[CallCostBreakdown] = []

    def record(
        self,
        usage: TokenUsage | Mapping[str, Any],
        model: str,
        *,
        pricing_table: Mapping[str, ModelPricing] | None = None,
    ) -> CallCostBreakdown:
        """Calcula el costo de una llamada, la acumula en la sesión y retorna el desglose."""
        effective_table = self._pricing_table if pricing_table is None else pricing_table
        breakdown = price_model_call(usage, model, pricing_table=effective_table)
        self._calls.append(breakdown)
        return breakdown

    @property
    def calls(self) -> tuple[CallCostBreakdown, ...]:
        """Retorna la tupla inmutable de llamadas registradas en la sesión."""
        return tuple(self._calls)

    @property
    def call_count(self) -> int:
        """Cantidad de llamadas registradas."""
        return len(self._calls)

    @property
    def total_cost(self) -> Decimal:
        """Costo total acumulado en USD (`Decimal`)."""
        return sum((c.total_cost for c in self._calls), _ZERO)

    @property
    def total_cache_savings(self) -> Decimal:
        """Ahorro total en USD obtenido gracias a prompt caching."""
        return sum((c.cache_savings for c in self._calls), _ZERO)

    @property
    def total_uncached_input_tokens(self) -> int:
        """Total acumulado de tokens de entrada no cacheados."""
        return sum(c.uncached_input_tokens for c in self._calls)

    @property
    def total_cached_input_tokens(self) -> int:
        """Total acumulado de tokens de entrada cacheados."""
        return sum(c.cached_input_tokens for c in self._calls)

    @property
    def total_output_tokens(self) -> int:
        """Total acumulado de tokens de salida."""
        return sum(c.output_tokens for c in self._calls)

    @property
    def total_reasoning_tokens(self) -> int:
        """Total acumulado de tokens de razonamiento."""
        return sum(c.reasoning_tokens for c in self._calls)

    def cost_by_model(self) -> dict[str, Decimal]:
        """Retorna el costo acumulado por nombre de modelo."""
        totals: dict[str, Decimal] = {}
        for call in self._calls:
            totals[call.model] = totals.get(call.model, _ZERO) + call.total_cost
        return totals

    def remaining_budget(self) -> Decimal | None:
        """Retorna `budget_usd - total_cost`, o `None` si no hay presupuesto definido."""
        if self._budget_usd is None:
            return None
        return self._budget_usd - self.total_cost

    def is_over_budget(self) -> bool:
        """Retorna `True` solo si existe `budget_usd` y `total_cost > budget_usd`."""
        if self._budget_usd is None:
            return False
        return self.total_cost > self._budget_usd

    def reset(self) -> None:
        """Reinicia todos los contadores y llamadas acumuladas de la sesión."""
        self._calls.clear()
