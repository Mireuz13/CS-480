"""Suite determinista pytest para #04: Calculate Embedding Similarity.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import ast
import importlib.util
import inspect
import os
import sys
import warnings
from pathlib import Path
from types import ModuleType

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
dot_product = mod.dot_product
cosine_similarity = mod.cosine_similarity
pairwise_cosine_matrix = mod.pairwise_cosine_matrix


def test_dot_product_exact_and_scale_sensitive_vs_cosine() -> None:
    query = [1.0, 0.0]
    large_angled = [10.0, 10.0]  # ángulo 45° -> dot = 10.0, cos ≈ 0.7071
    aligned_short = [2.0, 0.0]   # ángulo 0°  -> dot = 2.0,  cos = 1.0

    assert dot_product(query, large_angled) == pytest.approx(10.0)
    assert dot_product(query, aligned_short) == pytest.approx(2.0)
    assert cosine_similarity(query, aligned_short) > cosine_similarity(query, large_angled)


def test_cosine_similarity_unit_normalization_matches_dot_product() -> None:
    u = np.array([3.0, -4.0, 12.0], dtype=np.float64)
    v = np.array([1.0, 2.0, 2.0], dtype=np.float64)
    u_unit = u / np.linalg.norm(u)
    v_unit = v / np.linalg.norm(v)

    assert cosine_similarity(u, v) == pytest.approx(dot_product(u_unit, v_unit), abs=1e-12)
    assert cosine_similarity(u, u * 100.0) == pytest.approx(1.0, abs=1e-12)
    assert cosine_similarity(u, -u * 0.5) == pytest.approx(-1.0, abs=1e-12)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0, abs=1e-12)


def test_cosine_similarity_zero_norm_vectors_return_zero_without_nan_or_warning() -> None:
    zero = np.zeros(5, dtype=np.float64)
    nonzero = np.array([1.0, -2.0, 3.0, 0.5, -1.5], dtype=np.float64)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        s1 = cosine_similarity(zero, nonzero)
        s2 = cosine_similarity(nonzero, zero)
        s3 = cosine_similarity(zero, zero)

    assert not caught
    assert s1 == 0.0 and not np.isnan(s1)
    assert s2 == 0.0 and not np.isnan(s2)
    assert s3 == 0.0 and not np.isnan(s3)


def test_pairwise_cosine_matrix_matches_elementwise_cosine() -> None:
    rng = np.random.default_rng(seed=7)
    queries = rng.normal(size=(4, 8))
    docs = rng.normal(size=(6, 8))

    matrix = pairwise_cosine_matrix(queries, docs)
    assert matrix.dtype == np.float64
    assert matrix.shape == (4, 6)

    for i in range(queries.shape[0]):
        for j in range(docs.shape[0]):
            assert matrix[i, j] == pytest.approx(cosine_similarity(queries[i], docs[j]), abs=1e-12)


def test_pairwise_cosine_matrix_handles_zero_rows_and_empty_batches() -> None:
    queries = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 0.0]], dtype=np.float64)
    docs = np.array(
        [
            [2.0, 0.0, 0.0],
            [0.0, 0.0, 0.0],
            [0.0, 3.0, 4.0],
        ],
        dtype=np.float64,
    )

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        mat = pairwise_cosine_matrix(queries, docs)

    assert not caught
    assert not np.any(np.isnan(mat))
    np.testing.assert_allclose(mat, [[1.0, 0.0, 0.0], [0.0, 0.0, 0.0]], atol=1e-12)

    empty_q = np.empty((0, 3), dtype=np.float64)
    empty_d = np.empty((0, 3), dtype=np.float64)
    assert pairwise_cosine_matrix(empty_q, docs).shape == (0, 3)
    assert pairwise_cosine_matrix(queries, empty_d).shape == (2, 0)


def test_pairwise_cosine_matrix_is_vectorized_without_python_loops() -> None:
    res = pairwise_cosine_matrix([[1.0, 0.0]], [[1.0, 0.0]])
    np.testing.assert_allclose(res, [[1.0]], atol=1e-12)

    source = inspect.getsource(pairwise_cosine_matrix)
    tree = ast.parse(source)
    loop_nodes = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.ListComp, ast.GeneratorExp))
    ]
    assert loop_nodes == [], "pairwise_cosine_matrix debe ser vectorizada en NumPy sin bucles."


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ([1.0, 2.0], [1.0, 2.0, 3.0]),  # dimensiones incompatibles
        ([], []),                       # vacíos
        ([[1.0, 2.0]], [[1.0, 2.0]]),   # 2D en lugar de 1D
        (1.0, [1.0]),                   # escalar 0D
        ([1.0, np.nan], [1.0, 2.0]),    # NaN
        ([1.0, 2.0], [1.0, np.inf]),    # Inf
    ],
)
def test_1d_functions_raise_value_error_on_invalid_inputs(a: object, b: object) -> None:
    with pytest.raises(ValueError):
        dot_product(a, b)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        cosine_similarity(a, b)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("queries", "documents"),
    [
        ([1.0, 2.0], [[1.0, 2.0]]),           # queries 1D
        ([[1.0, 2.0]], [1.0, 2.0]),           # documents 1D
        ([[1.0, 2.0]], [[1.0, 2.0, 3.0]]),    # D incompatible
        (np.empty((2, 0)), np.empty((2, 0))), # D == 0
        ([[1.0, np.nan]], [[1.0, 2.0]]),      # NaN
        ([[1.0, 2.0]], [[np.inf, 2.0]]),      # Inf
    ],
)
def test_pairwise_matrix_raises_value_error_on_invalid_inputs(
    queries: object, documents: object
) -> None:
    with pytest.raises(ValueError):
        pairwise_cosine_matrix(queries, documents)  # type: ignore[arg-type]
