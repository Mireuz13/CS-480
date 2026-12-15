"""#64: Price a Call (ps_064_price_a_call).

Semana: week_01_model_apis
Modo: implement | Stack: stdlib | Dificultad: easy

Implementa las estructuras, `normalize_usage`, `price_model_call` y `CostTracker`.
Ejecuta:
    uv run pytest week_01_model_apis/ps_064_price_a_call/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any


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
            if not isinstance(rate, Decimal) or not rate.is_finite() or rate < Decimal("0"):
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


def normalize_usage(usage: TokenUsage | Mapping[str, Any]) -> TokenUsage:
    """Convierte un `TokenUsage` o diccionario de uso (plano o estilo OpenAI) a `TokenUsage`.

    Claves soportadas:
    - Entrada total: `input_tokens` o `prompt_tokens`.
    - Entrada cacheada (subconjunto de entrada): `cached_input_tokens`, `cached_tokens`, o
      `prompt_tokens_details["cached_tokens"]`.
    - Salida: `output_tokens` o `completion_tokens`.
    - Razonamiento: `reasoning_tokens` o `completion_tokens_details["reasoning_tokens"]`.
    """
    raise NotImplementedError("TODO: Implementa normalize_usage en starter.py")


def price_model_call(
    usage: TokenUsage | Mapping[str, Any],
    model: str,
    pricing_table: Mapping[str, ModelPricing] | None = None,
) -> CallCostBreakdown:
    """Calcula el costo exacto con `Decimal` sin cobrar dos veces `cached_input_tokens`."""
    raise NotImplementedError("TODO: Implementa price_model_call en starter.py")


class CostTracker:
    """Acumulador de costos, ahorro por caché y presupuesto para una sesión de agente."""

    def __init__(
        self,
        pricing_table: Mapping[str, ModelPricing] | None = None,
        *,
        budget_usd: Decimal | None = None,
    ) -> None:
        raise NotImplementedError("TODO: Implementa CostTracker.__init__ en starter.py")

    def record(
        self,
        usage: TokenUsage | Mapping[str, Any],
        model: str,
        *,
        pricing_table: Mapping[str, ModelPricing] | None = None,
    ) -> CallCostBreakdown:
        """Calcula el costo de una llamada, la acumula en la sesión y retorna el desglose."""
        raise NotImplementedError("TODO: Implementa CostTracker.record en starter.py")

    @property
    def calls(self) -> tuple[CallCostBreakdown, ...]:
        """Retorna la tupla inmutable de llamadas registradas en la sesión."""
        raise NotImplementedError("TODO: Implementa CostTracker.calls en starter.py")

    @property
    def call_count(self) -> int:
        """Cantidad de llamadas registradas."""
        raise NotImplementedError("TODO: Implementa CostTracker.call_count en starter.py")

    @property
    def total_cost(self) -> Decimal:
        """Costo total acumulado en USD (`Decimal`)."""
        raise NotImplementedError("TODO: Implementa CostTracker.total_cost en starter.py")

    @property
    def total_cache_savings(self) -> Decimal:
        """Ahorro total en USD obtenido gracias a prompt caching."""
        raise NotImplementedError("TODO: Implementa CostTracker.total_cache_savings en starter.py")

    @property
    def total_uncached_input_tokens(self) -> int:
        """Total acumulado de tokens de entrada no cacheados."""
        raise NotImplementedError(
            "TODO: Implementa CostTracker.total_uncached_input_tokens en starter.py"
        )

    @property
    def total_cached_input_tokens(self) -> int:
        """Total acumulado de tokens de entrada cacheados."""
        raise NotImplementedError(
            "TODO: Implementa CostTracker.total_cached_input_tokens en starter.py"
        )

    @property
    def total_output_tokens(self) -> int:
        """Total acumulado de tokens de salida."""
        raise NotImplementedError("TODO: Implementa CostTracker.total_output_tokens en starter.py")

    @property
    def total_reasoning_tokens(self) -> int:
        """Total acumulado de tokens de razonamiento."""
        raise NotImplementedError("TODO: Implementa CostTracker.total_reasoning_tokens en starter.py")

    def cost_by_model(self) -> dict[str, Decimal]:
        """Retorna el costo acumulado por nombre de modelo."""
        raise NotImplementedError("TODO: Implementa CostTracker.cost_by_model en starter.py")

    def remaining_budget(self) -> Decimal | None:
        """Retorna `budget_usd - total_cost`, o `None` si no hay presupuesto definido."""
        raise NotImplementedError("TODO: Implementa CostTracker.remaining_budget en starter.py")

    def is_over_budget(self) -> bool:
        """Retorna `True` solo si existe `budget_usd` y `total_cost > budget_usd`."""
        raise NotImplementedError("TODO: Implementa CostTracker.is_over_budget en starter.py")

    def reset(self) -> None:
        """Reinicia todos los contadores y llamadas acumuladas de la sesión."""
        raise NotImplementedError("TODO: Implementa CostTracker.reset en starter.py")
