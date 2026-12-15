"""Suite determinista pytest para #73: Rerank With a Model That Understands the Question."""
from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest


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
CrossEncoderCandidate = mod.CrossEncoderCandidate
CrossEncoderResult = mod.CrossEncoderResult
sigmoid = mod.sigmoid
cross_encoder_rerank = mod.cross_encoder_rerank


class _FakeCrossEncoder:
    def __init__(self) -> None:
        self.batch_sizes: list[int] = []

    def predict(self, pairs: Sequence[tuple[str, str]]) -> Sequence[float]:
        self.batch_sizes.append(len(pairs))
        out: list[float] = []
        for query, text in pairs:
            q_low = query.lower()
            t_low = text.lower()
            if "cancelar" in q_low and "cancelar" in t_low:
                out.append(4.0)
            elif "cancelar" in q_low and "activar" in t_low:
                out.append(-3.5)
            else:
                out.append(0.0)
        return out


def test_sigmoid_extreme_values_no_overflow() -> None:
    assert sigmoid(0.0) == pytest.approx(0.5)
    assert sigmoid(1000.0) == pytest.approx(1.0)
    assert sigmoid(-1000.0) == pytest.approx(0.0)
    with pytest.raises(ValueError):
        sigmoid(float("nan"))


def test_cross_encoder_separates_false_lexical_friend_and_batches() -> None:
    cands = [
        CrossEncoderCandidate("d_activate", "Cómo activar tu suscripción anual", 0.95),
        CrossEncoderCandidate("d_other", "Política de facturación mensual", 0.60),
        CrossEncoderCandidate("d_cancel", "Cómo cancelar tu suscripción paso a paso", 0.55),
    ]
    model = _FakeCrossEncoder()
    res = cross_encoder_rerank(
        "¿cómo cancelar mi suscripción?",
        cands,
        model,
        top_k=3,
        batch_size=2,
        alpha=0.85,
    )
    assert model.batch_sizes == [2, 1]
    assert [r.doc_id for r in res] == ["d_cancel", "d_other", "d_activate"]
    assert res[0].calibrated_prob > 0.98
    assert res[2].calibrated_prob < 0.05


def test_min_prob_filters_irrelevant_candidates() -> None:
    cands = [
        CrossEncoderCandidate("d_activate", "Cómo activar tu suscripción anual", 0.99),
        CrossEncoderCandidate("d_cancel", "Cómo cancelar tu suscripción", 0.50),
    ]
    res = cross_encoder_rerank(
        "cancelar suscripción",
        cands,
        _FakeCrossEncoder(),
        min_prob=0.6,
    )
    assert [r.doc_id for r in res] == ["d_cancel"]


def test_alpha_zero_relies_on_first_stage_score_and_ties_break_by_doc_id() -> None:
    cands = [
        CrossEncoderCandidate("d_b", "otro", 0.8),
        CrossEncoderCandidate("d_a", "cancelar", 0.2),
    ]
    res = cross_encoder_rerank(
        "cancelar",
        cands,
        _FakeCrossEncoder(),
        alpha=0.0,
    )
    assert [r.doc_id for r in res] == ["d_b", "d_a"]


def test_empty_candidates_and_zero_top_k() -> None:
    model = _FakeCrossEncoder()
    assert cross_encoder_rerank("q", [], model, top_k=3) == []
    assert cross_encoder_rerank("q", [CrossEncoderCandidate("d1", "x", 0.5)], model, top_k=0) == []
    assert model.batch_sizes == []


def test_invalid_hyperparams_raise_value_error() -> None:
    model = _FakeCrossEncoder()
    cands = [CrossEncoderCandidate("d1", "x", 0.5)]
    with pytest.raises(ValueError):
        cross_encoder_rerank("q", cands, model, batch_size=0)
    with pytest.raises(ValueError):
        cross_encoder_rerank("q", cands, model, alpha=1.2)
    with pytest.raises(ValueError):
        cross_encoder_rerank("q", cands, model, min_prob=-0.1)


@pytest.mark.live
def test_live_cross_encoder_hf_model() -> None:
    if not os.environ.get("HF_LIVE_TEST"):
        pytest.skip("Set HF_LIVE_TEST=1 to run live CrossEncoder test.")
    pytest.skip("Live CrossEncoder test requires external model download.")
