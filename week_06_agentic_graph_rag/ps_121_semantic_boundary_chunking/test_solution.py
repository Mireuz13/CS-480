"""Tests for #121 — Semantic Boundary Chunking."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_121_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
split_sentences_safe = mod.split_sentences_safe
adjacent_similarities = mod.adjacent_similarities
semantic_chunk_text = mod.semantic_chunk_text


class _StaticSentenceEmbedder:
    def __init__(self, vectors: list[list[float]]) -> None:
        self._vectors = vectors

    def embed_sentences(self, sentences: Sequence[str]) -> Sequence[Sequence[float]]:
        return self._vectors[: len(sentences)]


def test_semantic_cut_splits_at_cosine_drop_point() -> None:
    """Slide 5 sanity check: sims [0.90, 0.12, 0.87] with threshold=0.45 cuts between s1 and s2."""
    text = "Topic A part 1. Topic A part 2. Topic B part 1. Topic B part 2."
    # Vectors with consecutive sims ~ [0.90, ~0.12, 0.87]
    v0 = [1.0, 0.0]
    v1 = [0.90, math.sqrt(1 - 0.90**2)]  # [0.90, 0.4359]
    v2 = [-0.30, math.sqrt(1 - 0.09)]    # dot(v1, v2) = -0.27 + 0.416 = 0.146 < 0.45
    v3 = [-0.70, math.sqrt(1 - 0.49)]    # dot(v2, v3) = 0.21 + 0.681 = 0.891 > 0.45
    embedder = _StaticSentenceEmbedder([v0, v1, v2, v3])

    chunks = semantic_chunk_text(text, embedder, similarity_threshold=0.45, max_chars_per_chunk=500)
    assert len(chunks) == 2
    assert chunks[0].sentences == ("Topic A part 1.", "Topic A part 2.")
    assert chunks[1].sentences == ("Topic B part 1.", "Topic B part 2.")


def test_min_sentences_prevents_tiny_early_orphan_splits() -> None:
    text = (
        "Nota v1.2 corta. Detalle técnico del sistema. "
        "Confirmación adicional. Nuevo tópico completamente distinto."
    )
    embedder = _StaticSentenceEmbedder(
        [[1.0, 0.0], [0.0, 1.0], [0.0, 1.0], [1.0, 0.0]]
    )
    chunks = semantic_chunk_text(
        text,
        embedder,
        similarity_threshold=0.5,
        min_sentences_per_chunk=2,
        max_chars_per_chunk=500,
    )
    # Drop after sentence 0 is skipped (len=1 < min=2); drop after sentence 2 splits cleanly.
    assert len(chunks) == 2
    assert len(chunks[0].sentences) == 3
    assert "v1.2" in chunks[0].text


def test_uniform_homogeneous_text_splits_on_max_chars_guard() -> None:
    text = "Uno texto homogéneo largo. Dos texto homogéneo largo. Tres texto homogéneo largo. Cuatro texto homogéneo largo."
    embedder = _StaticSentenceEmbedder([[1.0, 0.0]] * 4)
    chunks = semantic_chunk_text(
        text,
        embedder,
        similarity_threshold=0.45,
        max_chars_per_chunk=60,
    )
    assert len(chunks) >= 2
    assert all(ch.char_count <= 60 for ch in chunks)


def test_percentile_mode_empty_input_and_invalid_args() -> None:
    assert semantic_chunk_text("   ", _StaticSentenceEmbedder([])) == []
    text = "S1 alpha. S2 alpha. S3 beta. S4 beta."
    embedder = _StaticSentenceEmbedder([[1.0, 0.0], [0.99, 0.14], [0.0, 1.0], [0.1, 0.995]])
    chunks = semantic_chunk_text(text, embedder, similarity_threshold=None, valley_percentile=20.0)
    assert len(chunks) == 2

    assert split_sentences_safe("API v2.1 cuesta 9.5 USD.") == ["API v2.1 cuesta 9.5 USD."]
    sims = adjacent_similarities([[1.0, 0.0], [0.0, 1.0]])
    assert sims == [0.0]

    with pytest.raises(ValueError):
        semantic_chunk_text("A. B.", _StaticSentenceEmbedder([[1.0], [1.0, 0.0]]))
    with pytest.raises(ValueError):
        semantic_chunk_text("A. B.", embedder, max_chars_per_chunk=0)
