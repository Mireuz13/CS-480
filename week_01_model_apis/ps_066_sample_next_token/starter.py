"""#66: Sample the Next Token (ps_066_sample_next_token).

Semana: week_01_model_apis
Modo: implement | Stack: stdlib | Dificultad: medium

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_066_sample_next_token/test_solution.py -v
"""
from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from typing import overload


@overload
def softmax(logits: Sequence[float], temperature: float = 1.0) -> list[float]: ...


@overload
def softmax(logits: Mapping[str, float], temperature: float = 1.0) -> dict[str, float]: ...


def softmax(
    logits: Sequence[float] | Mapping[str, float],
    temperature: float = 1.0,
) -> list[float] | dict[str, float]:
    """Calcula `softmax` numéricamente estable restando `max(logits)`.

    Reglas:
    - Valida `temperature > 0.0` (finito, no booleano), entrada no vacía, sin `NaN` ni `+inf`,
      y con al menos un logit finito (permite `float("-inf")` para tokens enmascarados).
    - Aplica `(z - max_logit) / temperature` antes de `math.exp` para evitar overflow y `0/0`.
    - Retorna `list[float]` si `logits` es `Sequence[float]`, o `dict[str, float]` si es `Mapping`.
    """
    raise NotImplementedError("TODO: Implementa softmax en starter.py")


@overload
def filter_top_k(probs: Sequence[float], top_k: int) -> list[float]: ...


@overload
def filter_top_k(probs: Mapping[str, float], top_k: int) -> dict[str, float]: ...


def filter_top_k(
    probs: Sequence[float] | Mapping[str, float],
    top_k: int,
) -> list[float] | dict[str, float]:
    """Conserva únicamente los `top_k` tokens de mayor probabilidad y renormaliza a `1.0`.

    Reglas:
    - Valida `top_k >= 1` (entero, no booleano) y distribución válida (no vacía, sin negativos, suma > 0).
    - Ante empates exactos de probabilidad, conserva primero los tokens que aparecen antes.
    - Los tokens descartados quedan en `0.0` conservando las posiciones/claves originales.
    """
    raise NotImplementedError("TODO: Implementa filter_top_k en starter.py")


@overload
def filter_top_p(probs: Sequence[float], top_p: float) -> list[float]: ...


@overload
def filter_top_p(probs: Mapping[str, float], top_p: float) -> dict[str, float]: ...


def filter_top_p(
    probs: Sequence[float] | Mapping[str, float],
    top_p: float,
) -> list[float] | dict[str, float]:
    """Aplica *nucleus sampling* (`top_p`) y renormaliza las probabilidades retenidas a `1.0`.

    Reglas:
    - Valida `0.0 < top_p <= 1.0` y distribución válida (no vacía, sin negativos, suma > 0).
    - Ordena probabilidades descendentemente (desempate estable por orden de aparición) y
      conserva el prefijo mínimo cuya suma sea `>= top_p`, siempre dejando al menos 1 token.
    - Los tokens descartados quedan en `0.0` conservando las posiciones/claves originales.
    """
    raise NotImplementedError("TODO: Implementa filter_top_p en starter.py")


@overload
def sample_next_token(
    logits: Sequence[float],
    *,
    temperature: float = 1.0,
    top_k: int | None = None,
    top_p: float | None = None,
    rng: random.Random | None = None,
) -> int: ...


@overload
def sample_next_token(
    logits: Mapping[str, float],
    *,
    temperature: float = 1.0,
    top_k: int | None = None,
    top_p: float | None = None,
    rng: random.Random | None = None,
) -> str: ...


def sample_next_token(
    logits: Sequence[float] | Mapping[str, float],
    *,
    temperature: float = 1.0,
    top_k: int | None = None,
    top_p: float | None = None,
    rng: random.Random | None = None,
) -> int | str:
    """Muestrea el siguiente token desde `logits` con temperatura, `top_k` y `top_p`.

    Reglas:
    - Valida `logits`, `temperature >= 0.0`, `top_k` (si no es `None`) y `top_p` (si no es `None`).
    - Si `temperature == 0.0`, ejecuta decodificación *greedy* determinista (argmax con
      desempate estable por orden de aparición) sin dividir por cero.
    - Si `temperature > 0.0`, calcula `softmax(..., temperature)`, aplica `filter_top_k`
      (si procede), luego `filter_top_p` (si procede), y muestrea usando `rng`.
    - Retorna `int` (índice) para `Sequence[float]` o `str` (token) para `Mapping[str, float]`.
    """
    raise NotImplementedError("TODO: Implementa sample_next_token en starter.py")
