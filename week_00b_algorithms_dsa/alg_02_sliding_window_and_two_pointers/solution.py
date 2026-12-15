"""Solución de referencia para alg_02: Ventana Deslizante y Dos Punteros."""
from __future__ import annotations

from collections.abc import Sequence


def chunk_tokens_with_overlap(
    tokens: Sequence[str],
    window_size: int,
    overlap: int = 0,
) -> list[list[str]]:
    """Divide `tokens` en ventanas con solapamiento en O(N) sin colas redundantes."""
    if isinstance(window_size, bool) or window_size <= 0:
        raise ValueError("window_size must be an integer >= 1.")
    if isinstance(overlap, bool) or overlap < 0 or overlap >= window_size:
        raise ValueError("overlap must satisfy 0 <= overlap < window_size.")

    total = len(tokens)
    if total == 0:
        return []

    stride = window_size - overlap
    chunks: list[list[str]] = []
    start = 0

    while start < total:
        end = start + window_size
        chunks.append(list(tokens[start:end]))
        if end >= total:
            break
        start += stride

    return chunks


def longest_subarray_within_budget(
    costs: Sequence[int],
    max_budget: int,
) -> tuple[int, int] | None:
    """Retorna el rango semiabierto `(start, end)` más largo con suma <= `max_budget` en O(N)."""
    if isinstance(max_budget, bool) or max_budget < 0:
        raise ValueError("max_budget must be a non-negative integer.")

    left = 0
    window_sum = 0
    best_len = 0
    best_range: tuple[int, int] | None = None

    for right, cost in enumerate(costs):
        if isinstance(cost, bool) or cost < 0:
            raise ValueError("All costs must be non-negative integers.")
        window_sum += cost
        while window_sum > max_budget and left <= right:
            window_sum -= costs[left]
            left += 1

        window_len = right - left + 1
        if window_len > best_len:
            best_len = window_len
            best_range = (left, right + 1)

    return best_range
