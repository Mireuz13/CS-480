"""Suite determinista pytest para #06: Generate Embeddings with Hugging Face.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import contextlib
import importlib
import importlib.util
import os
import sys
import warnings
from collections.abc import Iterator, Sequence
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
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
TokenEncodingBatch = mod.TokenEncodingBatch
DeterministicMockEncoder = mod.DeterministicMockEncoder
HuggingFaceEncoderBackend = mod.HuggingFaceEncoderBackend
mean_pool_embeddings = mod.mean_pool_embeddings
l2_normalize_rows = mod.l2_normalize_rows
embed_texts = mod.embed_texts
load_hf_encoder = mod.load_hf_encoder


def test_mean_pool_embeddings_ignores_nonzero_pad_tokens() -> None:
    # Ejemplo exacto de Sesión 1 OpenMAIC: <pad> tiene valores altos [8.0, 8.0]
    token_embeddings = np.array(
        [
            [[3.0, 0.0], [1.0, 4.0], [8.0, 8.0]],
            [[2.0, 6.0], [4.0, 2.0], [6.0, 4.0]],
        ],
        dtype=np.float64,
    )
    attention_mask = np.array([[1, 1, 0], [1, 1, 1]], dtype=np.float64)

    pooled = mean_pool_embeddings(token_embeddings, attention_mask)
    assert pooled.dtype == np.float64
    assert pooled.shape == (2, 2)
    np.testing.assert_allclose(pooled, [[2.0, 2.0], [4.0, 4.0]], atol=1e-12)


def test_mean_pool_embeddings_all_zero_mask_returns_zeros_without_nan() -> None:
    token_embeddings = np.array([[[5.0, -3.0, 2.0], [9.0, 9.0, 9.0]]], dtype=np.float64)
    attention_mask = np.array([[0, 0]], dtype=np.float64)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pooled = mean_pool_embeddings(token_embeddings, attention_mask)

    assert not caught
    assert not np.any(np.isnan(pooled))
    np.testing.assert_allclose(pooled, [[0.0, 0.0, 0.0]], atol=1e-12)


def test_l2_normalize_rows_produces_unit_vectors_and_handles_zero_row() -> None:
    matrix = np.array(
        [
            [3.0, 4.0, 0.0],
            [0.0, 0.0, 0.0],
            [-6.0, 0.0, 8.0],
        ],
        dtype=np.float64,
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        normed = l2_normalize_rows(matrix)

    assert not caught
    assert not np.any(np.isnan(normed))
    np.testing.assert_allclose(normed[0], [0.6, 0.8, 0.0], atol=1e-12)
    np.testing.assert_allclose(normed[1], [0.0, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(normed[2], [-0.6, 0.0, 0.8], atol=1e-12)
    assert np.linalg.norm(normed[0]) == pytest.approx(1.0, abs=1e-12)


def test_embed_texts_is_invariant_to_batch_size_despite_nonzero_padding() -> None:
    encoder = DeterministicMockEncoder(dimension=12, pad_fill_value=99.0)
    short_text = "rag retrieval"
    corpus = [
        short_text,
        "this is a much longer document with many distinct tokens padding short sequences",
        "bm25 lexical search",
        "dense passage retriever",
    ]

    single = embed_texts([short_text], encoder=encoder, batch_size=1, normalize=True)
    batched = embed_texts(corpus, encoder=encoder, batch_size=4, normalize=True)
    chunked = embed_texts(corpus, encoder=encoder, batch_size=2, normalize=True)

    assert batched.shape == (4, 12)
    np.testing.assert_allclose(single[0], batched[0], atol=1e-12)
    np.testing.assert_allclose(batched, chunked, atol=1e-12)
    norms = np.linalg.norm(batched, axis=1)
    np.testing.assert_allclose(norms, np.ones(4), atol=1e-12)


def test_embed_texts_normalize_false_preserves_raw_pooled_magnitude() -> None:
    encoder = DeterministicMockEncoder(dimension=8, pad_fill_value=5.0)
    texts = ["alpha beta", "alpha beta"]

    raw_emb = embed_texts(texts, encoder=encoder, batch_size=2, normalize=False)
    unit_emb = embed_texts(texts, encoder=encoder, batch_size=2, normalize=True)

    assert np.linalg.norm(raw_emb[0]) != pytest.approx(1.0, abs=1e-3)
    np.testing.assert_allclose(raw_emb[0], raw_emb[1], atol=1e-12)
    np.testing.assert_allclose(l2_normalize_rows(raw_emb), unit_emb, atol=1e-12)


def test_embed_texts_empty_sequence_and_invalid_batch_size() -> None:
    encoder = DeterministicMockEncoder(dimension=10)
    empty = embed_texts([], encoder=encoder, batch_size=4)
    assert empty.shape == (0, 10)
    assert empty.dtype == np.float64

    with pytest.raises(ValueError):
        embed_texts(["hello"], encoder=encoder, batch_size=0)
    with pytest.raises(ValueError):
        embed_texts(["hello"], encoder=encoder, batch_size=-1)


@pytest.mark.parametrize(
    ("emb", "mask"),
    [
        (np.ones((2, 3)), np.ones((2, 3))),             # emb 2D en lugar de 3D
        (np.ones((2, 3, 4)), np.ones((2, 3, 1))),       # mask 3D en lugar de 2D
        (np.ones((2, 3, 4)), np.ones((2, 2))),          # T mismatch
        (np.ones((2, 3, 0)), np.ones((2, 3))),          # D == 0
        ([[[1.0, np.nan]]], [[1.0]]),                   # NaN en emb
        ([[[1.0, 2.0]]], [[-1.0]]),                     # peso negativo en mask
    ],
)
def test_mean_pool_validation_errors(emb: object, mask: object) -> None:
    with pytest.raises(ValueError):
        mean_pool_embeddings(emb, mask)  # type: ignore[arg-type]


def test_hf_backend_adapter_works_offline_with_fake_torch_objects() -> None:
    class FakeTensor:
        def __init__(self, arr: np.ndarray[Any, Any]) -> None:
            self._arr = arr
            self.moved_to: str | None = None

        def to(self, device: str) -> FakeTensor:
            self.moved_to = device
            return self

        def detach(self) -> FakeTensor:
            return self

        def cpu(self) -> FakeTensor:
            return self

        def numpy(self) -> np.ndarray[Any, Any]:
            return self._arr

    class FakeTorch:
        def __init__(self) -> None:
            self.no_grad_entered = False

        @contextlib.contextmanager
        def no_grad(self) -> Iterator[None]:
            self.no_grad_entered = True
            yield

    class FakeTokenizer:
        def __init__(self) -> None:
            self.last_kwargs: dict[str, Any] = {}

        def __call__(self, texts: Sequence[str], **kwargs: Any) -> dict[str, FakeTensor]:
            self.last_kwargs = dict(kwargs)
            return {
                "input_ids": FakeTensor(np.array([[101, 102, 0], [101, 200, 300]])),
                "attention_mask": FakeTensor(np.array([[1, 1, 0], [1, 1, 1]], dtype=np.float64)),
            }

    class FakeModel:
        def __init__(self) -> None:
            self.config = SimpleNamespace(hidden_size=2)
            self.eval_called = False
            self.device = "unset"

        def to(self, device: str) -> FakeModel:
            self.device = device
            return self

        def eval(self) -> FakeModel:
            self.eval_called = True
            return self

        def __call__(self, **inputs: Any) -> SimpleNamespace:
            assert inputs["input_ids"].moved_to == "cpu"
            hidden = np.array(
                [
                    [[3.0, 0.0], [1.0, 4.0], [50.0, 50.0]],
                    [[1.0, 1.0], [3.0, 3.0], [2.0, 2.0]],
                ],
                dtype=np.float64,
            )
            return SimpleNamespace(last_hidden_state=FakeTensor(hidden))

    fake_torch = FakeTorch()
    fake_tok = FakeTokenizer()
    fake_model = FakeModel()
    backend = HuggingFaceEncoderBackend(fake_tok, fake_model, fake_torch, device="cpu", max_length=128)

    embeddings = embed_texts(["hi", "hello world here"], encoder=backend, batch_size=2, normalize=False)
    assert fake_model.eval_called is True
    assert fake_torch.no_grad_entered is True
    assert fake_tok.last_kwargs["padding"] is True
    assert fake_tok.last_kwargs["truncation"] is True
    assert fake_tok.last_kwargs["max_length"] == 128
    assert fake_tok.last_kwargs["return_tensors"] == "pt"
    assert backend.dimension == 2
    np.testing.assert_allclose(embeddings, [[2.0, 2.0], [2.0, 2.0]], atol=1e-12)


def test_load_hf_encoder_missing_dependency_raises_clear_import_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import = importlib.import_module

    def fake_import(name: str, package: str | None = None) -> Any:
        if name in {"torch", "transformers"}:
            raise ModuleNotFoundError(f"No module named '{name}'")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", fake_import)
    with pytest.raises(ImportError, match="retrieval"):
        load_hf_encoder("sentence-transformers/all-MiniLM-L6-v2")
