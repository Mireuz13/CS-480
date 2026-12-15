"""Solución de referencia para alg_10: LCS, Levenshtein y Parches Tolerantes a Drift."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def lcs_length_and_sequence(a: Sequence[T], b: Sequence[T]) -> tuple[int, list[T]]:
    """Calcula la longitud y una Subsecuencia Común Más Larga (LCS) entre `a` y `b`."""
    n = len(a)
    m = len(b)
    if n == 0 or m == 0:
        return (0, [])

    dp: list[list[int]] = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        ai = a[i]
        row = dp[i]
        next_row = dp[i + 1]
        for j in range(m - 1, -1, -1):
            if ai == b[j]:
                row[j] = 1 + next_row[j + 1]
            else:
                row[j] = next_row[j] if next_row[j] >= row[j + 1] else row[j + 1]

    seq: list[T] = []
    i = 0
    j = 0
    while i < n and j < m:
        if a[i] == b[j]:
            seq.append(a[i])
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            i += 1
        else:
            j += 1

    return (dp[0][0], seq)


def levenshtein_distance(s1: Sequence[T], s2: Sequence[T]) -> int:
    """Calcula la distancia de Levenshtein entre `s1` y `s2` en espacio O(min(|s1|, |s2|))."""
    if len(s1) < len(s2):
        s1, s2 = s2, s1

    m = len(s2)
    if m == 0:
        return len(s1)

    prev_row = list(range(m + 1))
    for i, item1 in enumerate(s1, start=1):
        curr_row = [i] + [0] * m
        for j, item2 in enumerate(s2, start=1):
            cost = 0 if item1 == item2 else 1
            curr_row[j] = min(
                prev_row[j] + 1,       # borrado
                curr_row[j - 1] + 1,   # inserción
                prev_row[j - 1] + cost,  # sustitución / coincidencia
            )
        prev_row = curr_row

    return prev_row[m]


def apply_fuzzy_patch(
    lines: Sequence[str],
    target_block: Sequence[str],
    replacement_block: Sequence[str],
    max_distance: int,
) -> list[str]:
    """Aplica un parche buscando la ventana contigua de `lines` más cercana a `target_block`."""
    if max_distance < 0:
        raise ValueError(f"max_distance must be >= 0, got {max_distance!r}.")
    if not target_block:
        raise ValueError("target_block must not be empty.")
    if not lines:
        raise ValueError("lines is empty; no matching block found.")

    target_str = "\n".join(target_block)
    target_len = len(target_str)
    num_lines = len(lines)

    best_distance: int | None = None
    best_spans: list[tuple[int, int]] = []

    for start in range(num_lines):
        window_char_len = 0
        for end in range(start + 1, num_lines + 1):
            line_len = len(lines[end - 1])
            window_char_len += line_len if end == start + 1 else 1 + line_len

            # Cota inferior exacta: |len(a) - len(b)| <= levenshtein(a, b).
            # Como `window_char_len` crece estrictamente al avanzar `end`, podemos cortar.
            if window_char_len - target_len > max_distance:
                break
            if target_len - window_char_len > max_distance:
                continue

            window_str = "\n".join(lines[start:end])
            dist = 0 if window_str == target_str else levenshtein_distance(window_str, target_str)
            if dist > max_distance:
                continue

            if best_distance is None or dist < best_distance:
                best_distance = dist
                best_spans = [(start, end)]
            elif dist == best_distance:
                best_spans.append((start, end))

    if best_distance is None:
        raise ValueError(f"No matching block found within max_distance={max_distance}.")
    if len(best_spans) > 1:
        raise ValueError(
            f"Ambiguous fuzzy patch: {len(best_spans)} windows share minimum distance {best_distance}."
        )

    best_start, best_end = best_spans[0]
    return [*lines[:best_start], *replacement_block, *lines[best_end:]]
