"""Tests for #122 — ColBERT Late Interaction (MaxSim)."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_122_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TokenDocument = mod.TokenDocument
normalize_token_matrix = mod.normalize_token_matrix
maxsim_score = mod.maxsim_score
rank_colbert = mod.rank_colbert


def test_maxsim_beats_mean_pooling_style_averaging_and_aligns_tokens() -> None:
    """Slide 5 sanity check: sharp multi-token match beats diluted medium overlap."""
    q0 = [1.0, 0.0, 0.0]
    q1 = [0.0, 1.0, 0.0]
    doc_a = TokenDocument(
        doc_id="doc_a",
        text="exact sharp token matches at indices 1 and 0",
        token_embeddings=(
            (0.15, 0.85, math.sqrt(max(0.0, 1.0 - 0.15**2 - 0.85**2))),
            (0.20, 0.90, math.sqrt(max(0.0, 1.0 - 0.20**2 - 0.90**2))),
            (0.85, 0.10, math.sqrt(max(0.0, 1.0 - 0.85**2 - 0.10**2))),
        ),
    )
    # Build doc_b with uniform medium 0.60 similarity on q0 and 0.55 on q1?
    # Better: orthogonal-basis vectors matching Slide 5 matrix values:
    # row q0: [0.60, 0.55, 0.50], row q1: [0.60, 0.55, 0.50] with 3D unit vectors:
    b0 = (0.60, 0.60, math.sqrt(1.0 - 0.72))
    b1 = (0.55, 0.55, math.sqrt(1.0 - 0.605))
    b2 = (0.50, 0.50, math.sqrt(1.0 - 0.50))
    doc_b = TokenDocument(
        doc_id="doc_b",
        text="lukewarm blended document",
        token_embeddings=(b0, b1, b2),
    )

    ranked = rank_colbert([q0, q1], [doc_b, doc_a], top_k=2)
    assert [m.doc_id for m in ranked] == ["doc_a", "doc_b"]
    # doc_a: q0 matches idx 2 (0.85), q1 matches idx 1 (0.90) => 1.75
    assert math.isclose(ranked[0].score, 1.75, rel_tol=1e-6)
    assert ranked[0].best_doc_token_indices == (2, 1)
    # doc_b: q0 matches idx 0 (0.60), q1 matches idx 0 (0.60) => 1.20
    assert math.isclose(ranked[1].score, 1.20, rel_tol=1e-6)


def test_per_token_l2_normalization_prevents_large_norm_hijack() -> None:
    """Unnormalized token vectors with huge magnitude must not inflate cosine similarity."""
    q_tokens = [[10.0, 0.0], [0.0, 5.0]]
    d_huge_noisy = [[100.0, 100.0], [0.0, 0.1]]
    d_exact = [[0.5, 0.0], [0.0, 0.2]]

    score_noisy, _, _ = maxsim_score(q_tokens, d_huge_noisy)
    score_exact, _, _ = maxsim_score(q_tokens, d_exact)
    assert math.isclose(score_exact, 2.0, rel_tol=1e-6)
    assert score_exact > score_noisy


def test_padding_mask_excludes_poisoned_pad_tokens() -> None:
    """Contaminated <pad> positions must never participate in max_j."""
    q_tokens = [[1.0, 0.0], [0.0, 1.0], [0.0, 0.0]]
    q_mask = [True, True, False]
    # Doc has 1 real unrelated token [0, 0, 1]? Use 2D orthogonal-ish -> [-1, 0] and 2 masked pads matching q!
    doc_padded = TokenDocument(
        doc_id="doc_padded",
        text="short real text with masked pads",
        token_embeddings=((0.0, -1.0), (1.0, 0.0), (0.0, 1.0)),
        token_mask=(True, False, False),
    )
    score, per_tok, best_idxs = maxsim_score(
        q_tokens,
        doc_padded.token_embeddings,
        query_mask=q_mask,
        doc_mask=doc_padded.token_mask,
    )
    # q0=[1,0] dot d0=[0,-1] = 0.0; q1=[0,1] dot d0=[0,-1] = -1.0 => total = -1.0
    assert best_idxs == (0, 0)
    assert per_tok == pytest.approx((0.0, -1.0))
    assert math.isclose(score, -1.0, rel_tol=1e-6)


def test_empty_sequences_or_fully_masked_return_zero_deterministically() -> None:
    assert maxsim_score([], [[1.0, 0.0]]) == (0.0, (), ())
    assert maxsim_score([[1.0, 0.0]], []) == (0.0, (), ())
    assert maxsim_score([[1.0, 0.0]], [[1.0, 0.0]], doc_mask=[False]) == (0.0, (), ())


def test_zero_norm_active_token_does_not_raise_or_nan() -> None:
    score, per_tok, best_idxs = maxsim_score(
        [[0.0, 0.0], [1.0, 0.0]],
        [[1.0, 0.0], [0.0, 0.0]],
    )
    assert math.isfinite(score)
    assert math.isclose(score, 1.0, rel_tol=1e-6)
    assert per_tok == pytest.approx((0.0, 1.0))
    assert best_idxs == (0, 0)


def test_longer_document_filler_does_not_get_length_bonus_and_tie_breaks_by_doc_id() -> None:
    q_tokens = [[1.0, 0.0]]
    concise = TokenDocument("alpha", "concise", ((1.0, 0.0),))
    verbose_same = TokenDocument(
        "beta",
        "verbose with 4 filler tokens",
        ((1.0, 0.0), (0.5, 0.5), (0.0, 1.0), (0.2, 0.8), (0.3, 0.7)),
    )
    ranked = rank_colbert(q_tokens, [verbose_same, concise], top_k=2)
    assert math.isclose(ranked[0].score, 1.0, rel_tol=1e-6)
    assert math.isclose(ranked[1].score, 1.0, rel_tol=1e-6)
    assert [m.doc_id for m in ranked] == ["alpha", "beta"]


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        normalize_token_matrix([[1.0, 0.0], [1.0, 0.0, 0.0]])
    with pytest.raises(ValueError):
        normalize_token_matrix([[1.0, 0.0]], mask=[True, False])
    with pytest.raises(ValueError):
        maxsim_score([[1.0, 0.0]], [[1.0, 0.0, 0.0]])
    with pytest.raises(ValueError):
        rank_colbert([[1.0, 0.0]], [], top_k=-1)
    with pytest.raises(ValueError):
        rank_colbert([[1.0, 0.0]], [], top_k=True)
