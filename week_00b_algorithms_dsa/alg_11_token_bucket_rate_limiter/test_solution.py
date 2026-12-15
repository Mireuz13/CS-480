"""Suite determinista pytest para alg_11: Token Bucket y Sliding Window Rate Limiter.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest


class FakeClock:
    """Reloj determinista para evitar `time.sleep` en pruebas de rate limiting."""

    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> float:
        self.now += seconds
        return self.now


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TokenBucketLimiter = mod.TokenBucketLimiter
SlidingWindowRateLimiter = mod.SlidingWindowRateLimiter


def test_token_bucket_starts_full_and_refills_deterministically() -> None:
    clock = FakeClock(0.0)
    bucket = TokenBucketLimiter(capacity=100.0, refill_rate_per_sec=10.0, clock=clock)
    assert bucket.available_tokens == pytest.approx(100.0)
    assert bucket.consume(70) is True
    assert bucket.available_tokens == pytest.approx(30.0)

    # Avanza 3 segundos -> +30 tokens (60 disponibles), luego avanza mucho -> tope en capacity=100.
    clock.advance(3.0)
    assert bucket.available_tokens == pytest.approx(60.0)
    clock.advance(50.0)
    assert bucket.available_tokens == pytest.approx(100.0)


def test_token_bucket_failed_consume_does_not_drain_tokens() -> None:
    clock = FakeClock(10.0)
    bucket = TokenBucketLimiter(capacity=50.0, refill_rate_per_sec=5.0, clock=clock)
    assert bucket.consume(40) is True
    assert bucket.consume(20) is False
    assert bucket.available_tokens == pytest.approx(10.0)
    assert bucket.time_until_available(20) == pytest.approx(2.0)

    clock.advance(2.0)
    assert bucket.time_until_available(20) == pytest.approx(0.0)
    assert bucket.consume(20) is True
    assert bucket.available_tokens == pytest.approx(0.0)


def test_token_bucket_handles_zero_tokens_oversized_and_clock_jitter() -> None:
    clock = FakeClock(50.0)
    bucket = TokenBucketLimiter(capacity=10.0, refill_rate_per_sec=0.0, clock=clock)
    assert bucket.consume(0) is True
    assert bucket.consume(11) is False
    assert math.isinf(bucket.time_until_available(11))
    assert bucket.time_until_available(1) == pytest.approx(0.0)
    assert bucket.consume(1) is True

    # Si quedan 9 y refill_rate == 0, pedir 10 es imposible (inf) y retroceso de reloj no quita saldo.
    clock.now = 45.0
    assert bucket.available_tokens == pytest.approx(9.0)
    assert math.isinf(bucket.time_until_available(10))


def test_sliding_window_prevents_boundary_burst_double_spike() -> None:
    clock = FakeClock(0.0)
    rpm = SlidingWindowRateLimiter(max_requests=3, window_seconds=60.0, clock=clock)

    assert rpm.consume() is True
    clock.advance(20.0)
    assert rpm.consume() is True
    clock.advance(39.0)  # t = 59.0s (aún dentro de la ventana de 60s!)
    assert rpm.consume() is True
    assert rpm.remaining() == 0

    # A diferencia de una ventana fija, en t=59.5s NO se reinicia la cuota.
    clock.advance(0.5)  # t = 59.5s
    assert rpm.consume() is False
    assert rpm.time_until_available() == pytest.approx(0.5)

    # En t=60.0s exacto expira el evento de t=0.0s y se libera 1 cupo.
    clock.advance(0.5)  # t = 60.0s
    assert rpm.remaining() == 1
    assert rpm.consume() is True
    assert rpm.consume() is False  # El segundo evento vence en t=80.0s


def test_sliding_window_tpm_weighted_consumption_and_wait_calculation() -> None:
    clock = FakeClock(0.0)
    tpm = SlidingWindowRateLimiter(max_requests=1000, window_seconds=60.0, clock=clock)

    assert tpm.consume(400) is True   # t=0
    clock.advance(10.0)
    assert tpm.consume(400) is True   # t=10
    clock.advance(10.0)
    assert tpm.consume(200) is True   # t=20
    assert tpm.remaining() == 0

    # Pedir 600 tokens requiere que expiren (0, 400) y (10, 400) -> t=70s (faltan 50s desde t=20).
    assert tpm.consume(600) is False
    assert tpm.remaining() == 0  # El intento fallido no altera ni ensucia el log
    assert tpm.time_until_available(600) == pytest.approx(50.0)
    assert math.isinf(tpm.time_until_available(1001))


def test_combined_rpm_and_tpm_gating_with_single_clock() -> None:
    clock = FakeClock(0.0)
    rpm = SlidingWindowRateLimiter(max_requests=3, window_seconds=60.0, clock=clock)
    tpm = TokenBucketLimiter(capacity=1000.0, refill_rate_per_sec=1000.0 / 60.0, clock=clock)

    def send_llm_request(prompt_tokens: int) -> bool:
        if rpm.remaining() < 1 or tpm.available_tokens < prompt_tokens:
            return False
        return bool(rpm.consume(1) and tpm.consume(prompt_tokens))

    assert send_llm_request(400) is True
    assert send_llm_request(400) is True
    # Quedan 200 tokens; pedir 300 falla en TPM sin quemar cupo de RPM!
    assert send_llm_request(300) is False
    assert rpm.remaining() == 1
    assert send_llm_request(200) is True
    assert rpm.remaining() == 0

    # Avanza 30s -> TPM recargó 500 tokens, pero RPM sigue agotado hasta t=60s.
    clock.advance(30.0)
    assert tpm.available_tokens == pytest.approx(500.0)
    assert send_llm_request(100) is False


@pytest.mark.parametrize("bad_cap", [0.0, -5.0, math.nan, math.inf, True])
def test_token_bucket_invalid_init_raises_value_error(bad_cap: object) -> None:
    with pytest.raises(ValueError):
        TokenBucketLimiter(capacity=bad_cap, refill_rate_per_sec=1.0)  # type: ignore[arg-type]


def test_invalid_arguments_raise_value_error() -> None:
    clock = FakeClock(0.0)
    with pytest.raises(ValueError):
        TokenBucketLimiter(10.0, -1.0, clock=clock)
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(0, 60.0, clock=clock)
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(True, 60.0, clock=clock)
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(5, 0.0, clock=clock)

    tb = TokenBucketLimiter(10.0, 1.0, clock=clock)
    sw = SlidingWindowRateLimiter(5, 60.0, clock=clock)
    with pytest.raises(ValueError):
        tb.consume(-1.0)
    with pytest.raises(ValueError):
        tb.consume(True)
    with pytest.raises(ValueError):
        sw.consume(-1)
    with pytest.raises(ValueError):
        sw.consume(False)
