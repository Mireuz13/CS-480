"""Suite determinista pytest para alg_01: LRU Cache O(1) desde cero.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import ast
import importlib.util
import os
import sys
import time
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
LRUCache = mod.LRUCache


def test_put_get_and_len_basic() -> None:
    cache: LRUCache[str, int] = LRUCache(2)
    assert cache.capacity == 2
    assert len(cache) == 0
    assert cache.get("missing") is None

    cache.put("a", 1)
    cache.put("b", 2)
    assert len(cache) == 2
    assert cache.get("a") == 1
    assert cache.get("b") == 2


def test_evicts_least_recently_used_on_overflow() -> None:
    cache: LRUCache[str, str] = LRUCache(2)
    cache.put("p1", "resp1")
    cache.put("p2", "resp2")
    # p1 es LRU ahora; al insertar p3, p1 debe ser expulsado.
    cache.put("p3", "resp3")

    assert len(cache) == 2
    assert "p1" not in cache
    assert cache.get("p1") is None
    assert cache.get("p2") == "resp2"
    assert cache.get("p3") == "resp3"


def test_get_promotes_entry_to_mru() -> None:
    cache: LRUCache[str, int] = LRUCache(2)
    cache.put("a", 10)
    cache.put("b", 20)
    # Consultar "a" la vuelve MRU, dejando a "b" como LRU.
    assert cache.get("a") == 10
    cache.put("c", 30)

    assert "a" in cache
    assert "b" not in cache
    assert "c" in cache
    assert cache.get("a") == 10
    assert cache.get("c") == 30


def test_put_update_existing_key_refreshes_value_and_recency() -> None:
    cache: LRUCache[str, int] = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    # Actualizar "a" no debe evictar ni aumentar len, y debe mover "a" a MRU.
    cache.put("a", 100)
    assert len(cache) == 2

    cache.put("c", 3)
    assert "b" not in cache
    assert cache.get("a") == 100
    assert cache.get("c") == 3


def test_contains_does_not_mutate_recency_order() -> None:
    cache: LRUCache[str, int] = LRUCache(2)
    cache.put("oldest", 1)
    cache.put("newest", 2)

    assert "oldest" in cache
    assert "unknown" not in cache
    # Como `__contains__` NO refresca recencia, "oldest" sigue siendo LRU.
    cache.put("third", 3)
    assert "oldest" not in cache
    assert "newest" in cache
    assert "third" in cache


def test_capacity_one_replaces_single_slot() -> None:
    cache: LRUCache[int, str] = LRUCache(1)
    cache.put(1, "one")
    assert len(cache) == 1
    assert cache.get(1) == "one"

    cache.put(2, "two")
    assert len(cache) == 1
    assert 1 not in cache
    assert cache.get(2) == "two"

    cache.put(2, "two_updated")
    assert len(cache) == 1
    assert cache.get(2) == "two_updated"


def test_stores_falsy_and_none_values_accurately() -> None:
    cache: LRUCache[str, object] = LRUCache(4)
    cache.put("zero", 0)
    cache.put("empty", "")
    cache.put("flag", False)
    cache.put("null", None)

    assert len(cache) == 4
    assert "zero" in cache and cache.get("zero") == 0
    assert "empty" in cache and cache.get("empty") == ""
    assert "flag" in cache and cache.get("flag") is False
    assert "null" in cache and cache.get("null") is None


@pytest.mark.parametrize("bad_capacity", [0, -1, -100, False, True])
def test_invalid_capacity_raises_value_error(bad_capacity: int) -> None:
    with pytest.raises(ValueError):
        LRUCache(bad_capacity)


def test_forbids_ordered_dict_and_functools_lru_cache() -> None:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    tree = ast.parse((here / target_file).read_text(encoding="utf-8"))
    forbidden = {"OrderedDict", "lru_cache"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name not in forbidden
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                assert alias.name not in forbidden
        elif isinstance(node, ast.Name):
            assert node.id not in forbidden
        elif isinstance(node, ast.Attribute):
            assert node.attr not in forbidden


def test_o1_throughput_at_scale() -> None:
    # Instanciamos primero para que `starter.py` falle por NotImplementedError en verde/rojo rápido.
    cache: LRUCache[int, int] = LRUCache(5_000)
    start = time.perf_counter()
    for i in range(30_000):
        cache.put(i, i * 2)
        if i % 3 == 0:
            _ = cache.get(i - 100)
    elapsed = time.perf_counter() - start
    assert len(cache) == 5_000
    assert elapsed < 1.0
