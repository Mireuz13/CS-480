"""Solución de referencia para #66: Sample the Next Token."""
from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from typing import overload


def _validate_real_number(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    return float(value)


def _extract_logits(
    logits: Sequence[float] | Mapping[str, float],
) -> tuple[bool, list[str | int], list[float]]:
    if isinstance(logits, (str, bytes)):
        raise TypeError("logits must be a Sequence[float] or Mapping[str, float], not str/bytes.")

    if isinstance(logits, Mapping):
        if not logits:
            raise ValueError("logits mapping must not be empty.")
        keys: list[str | int] = []
        values: list[float] = []
        for token, raw_val in logits.items():
            if not isinstance(token, str):
                raise TypeError(f"Mapping token keys must be str, got {type(token).__name__}")
            val = _validate_real_number(raw_val, f"logit[{token!r}]")
            if math.isnan(val) or val == math.inf:
                raise ValueError(f"logit[{token!r}] must not be NaN or +inf, got {val}")
            keys.append(token)
            values.append(val)
        return True, keys, values

    if isinstance(logits, Sequence):
        if not logits:
            raise ValueError("logits sequence must not be empty.")
        keys = list(range(len(logits)))
        values = []
        for idx, raw_val in enumerate(logits):
            val = _validate_real_number(raw_val, f"logits[{idx}]")
            if math.isnan(val) or val == math.inf:
                raise ValueError(f"logits[{idx}] must not be NaN or +inf, got {val}")
            values.append(val)
        return False, keys, values

    raise TypeError(f"Unsupported logits container: {type(logits).__name__}")


def _extract_probs(
    probs: Sequence[float] | Mapping[str, float],
) -> tuple[bool, list[str | int], list[float]]:
    if isinstance(probs, (str, bytes)):
        raise TypeError("probs must be a Sequence[float] or Mapping[str, float], not str/bytes.")

    if isinstance(probs, Mapping):
        if not probs:
            raise ValueError("probs mapping must not be empty.")
        keys: list[str | int] = []
        values: list[float] = []
        for token, raw_val in probs.items():
            if not isinstance(token, str):
                raise TypeError(f"Mapping token keys must be str, got {type(token).__name__}")
            val = _validate_real_number(raw_val, f"prob[{token!r}]")
            if not math.isfinite(val) or val < 0.0:
                raise ValueError(f"prob[{token!r}] must be finite and >= 0, got {val}")
            keys.append(token)
            values.append(val)
        return True, keys, values

    if isinstance(probs, Sequence):
        if not probs:
            raise ValueError("probs sequence must not be empty.")
        keys = list(range(len(probs)))
        values = []
        for idx, raw_val in enumerate(probs):
            val = _validate_real_number(raw_val, f"probs[{idx}]")
            if not math.isfinite(val) or val < 0.0:
                raise ValueError(f"probs[{idx}] must be finite and >= 0, got {val}")
            values.append(val)
        return False, keys, values

    raise TypeError(f"Unsupported probs container: {type(probs).__name__}")


def _rebuild_container(
    is_mapping: bool,
    keys: list[str | int],
    values: list[float],
) -> list[float] | dict[str, float]:
    if is_mapping:
        return {str(k): v for k, v in zip(keys, values, strict=True)}
    return values


def _normalize_masked(values: list[float], keep_indices: set[int]) -> list[float]:
    kept_sum = sum(values[i] for i in keep_indices)
    if kept_sum <= 0.0:
        raise ValueError("Filtered probability mass must be > 0.")
    return [values[i] / kept_sum if i in keep_indices else 0.0 for i in range(len(values))]


@overload
def softmax(logits: Sequence[float], temperature: float = 1.0) -> list[float]: ...


@overload
def softmax(logits: Mapping[str, float], temperature: float = 1.0) -> dict[str, float]: ...


def softmax(
    logits: Sequence[float] | Mapping[str, float],
    temperature: float = 1.0,
) -> list[float] | dict[str, float]:
    """Calcula `softmax` numéricamente estable restando `max(logits)`."""
    temp = _validate_real_number(temperature, "temperature")
    if not math.isfinite(temp) or temp <= 0.0:
        raise ValueError(f"temperature must be finite and > 0.0 for softmax, got {temperature}")

    is_mapping, keys, values = _extract_logits(logits)
    finite_vals = [v for v in values if math.isfinite(v)]
    if not finite_vals:
        raise ValueError("At least one logit must be finite (not all -inf).")

    max_logit = max(finite_vals)
    unnormalized = [
        0.0 if v == -math.inf else math.exp((v - max_logit) / temp) for v in values
    ]
    total = sum(unnormalized)
    if total <= 0.0 or not math.isfinite(total):
        raise ValueError("Softmax normalization produced invalid total probability mass.")

    probs = [u / total for u in unnormalized]
    return _rebuild_container(is_mapping, keys, probs)


@overload
def filter_top_k(probs: Sequence[float], top_k: int) -> list[float]: ...


@overload
def filter_top_k(probs: Mapping[str, float], top_k: int) -> dict[str, float]: ...


def filter_top_k(
    probs: Sequence[float] | Mapping[str, float],
    top_k: int,
) -> list[float] | dict[str, float]:
    """Conserva los `top_k` tokens con mayor probabilidad y renormaliza a `1.0`."""
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError(f"top_k must be an integer >= 1, got {top_k!r}")

    is_mapping, keys, values = _extract_probs(probs)
    if sum(values) <= 0.0:
        raise ValueError("Total probability mass must be > 0.")

    if top_k >= len(values):
        return _rebuild_container(is_mapping, keys, _normalize_masked(values, set(range(len(values)))))

    ranked = sorted(enumerate(values), key=lambda pair: (-pair[1], pair[0]))
    keep_indices = {idx for idx, _ in ranked[:top_k]}
    return _rebuild_container(is_mapping, keys, _normalize_masked(values, keep_indices))


@overload
def filter_top_p(probs: Sequence[float], top_p: float) -> list[float]: ...


@overload
def filter_top_p(probs: Mapping[str, float], top_p: float) -> dict[str, float]: ...


def filter_top_p(
    probs: Sequence[float] | Mapping[str, float],
    top_p: float,
) -> list[float] | dict[str, float]:
    """Aplica *nucleus sampling* (`top_p`) conservando siempre al menos 1 token."""
    p_threshold = _validate_real_number(top_p, "top_p")
    if math.isnan(p_threshold) or p_threshold <= 0.0 or p_threshold > 1.0:
        raise ValueError(f"top_p must be in (0.0, 1.0], got {top_p}")

    is_mapping, keys, values = _extract_probs(probs)
    total = sum(values)
    if total <= 0.0:
        raise ValueError("Total probability mass must be > 0.")

    normalized = [v / total for v in values]
    ranked = sorted(enumerate(normalized), key=lambda pair: (-pair[1], pair[0]))

    keep_indices: set[int] = set()
    cumulative = 0.0
    for idx, prob in ranked:
        if not keep_indices:
            keep_indices.add(idx)
            cumulative += prob
            if cumulative >= p_threshold:
                break
            continue
        if prob <= 0.0:
            break
        keep_indices.add(idx)
        cumulative += prob
        if cumulative >= p_threshold:
            break

    return _rebuild_container(is_mapping, keys, _normalize_masked(normalized, keep_indices))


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
    """Muestrea el siguiente token de forma determinista con semilla opcional."""
    temp = _validate_real_number(temperature, "temperature")
    if not math.isfinite(temp) or temp < 0.0:
        raise ValueError(f"temperature must be finite and >= 0.0, got {temperature}")
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1):
        raise ValueError(f"top_k must be an integer >= 1, got {top_k!r}")
    if top_p is not None:
        p_val = _validate_real_number(top_p, "top_p")
        if math.isnan(p_val) or p_val <= 0.0 or p_val > 1.0:
            raise ValueError(f"top_p must be in (0.0, 1.0], got {top_p}")

    is_mapping, keys, values = _extract_logits(logits)
    if not any(math.isfinite(v) for v in values):
        raise ValueError("At least one logit must be finite (not all -inf).")

    if temp == 0.0:
        best_idx = max(range(len(values)), key=lambda i: values[i])
        return keys[best_idx]

    container: Sequence[float] | Mapping[str, float]
    if is_mapping:
        container = {str(k): v for k, v in zip(keys, values, strict=True)}
        probs_map = softmax(container, temperature=temp)
        if top_k is not None:
            probs_map = filter_top_k(probs_map, top_k)
        if top_p is not None:
            probs_map = filter_top_p(probs_map, top_p)
        active_items: list[tuple[str | int, float]] = [
            (tok, p) for tok, p in probs_map.items() if p > 0.0
        ]
    else:
        probs_seq = softmax(values, temperature=temp)
        if top_k is not None:
            probs_seq = filter_top_k(probs_seq, top_k)
        if top_p is not None:
            probs_seq = filter_top_p(probs_seq, top_p)
        active_items = [(idx, p) for idx, p in enumerate(probs_seq) if p > 0.0]

    sampler = rng if rng is not None else random.Random()
    total_mass = sum(p for _, p in active_items)
    target = sampler.random() * total_mass
    cumulative = 0.0
    for token, prob in active_items:
        cumulative += prob
        if target < cumulative:
            return token
    return active_items[-1][0]
