"""Suite determinista pytest para py_03: Dataclasses, Frozen e Inmutabilidad con Slots.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import dataclasses
import importlib.util
import os
import sys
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
UnoptimizedPromptRecord = mod.UnoptimizedPromptRecord
CacheKey = mod.CacheKey
PromptRecord = mod.PromptRecord
make_cache_key = mod.make_cache_key
measure_footprint_bytes = mod.measure_footprint_bytes
PromptCache = mod.PromptCache


def test_dataclasses_are_frozen_and_slotted_without_dict() -> None:
    key = CacheKey("gpt-4o", "Eres útil.", ("hola",), 0.0)
    rec = PromptRecord(key=key, response="Hola!", tokens_used=12, tags=("prod",))

    assert dataclasses.is_dataclass(CacheKey)
    assert dataclasses.is_dataclass(PromptRecord)
    assert hasattr(CacheKey, "__slots__")
    assert hasattr(PromptRecord, "__slots__")
    assert not hasattr(key, "__dict__")
    assert not hasattr(rec, "__dict__")


def test_frozen_instances_reject_attribute_mutation() -> None:
    key = make_cache_key("gpt-4o", "sys", ["msg1"])
    rec = PromptRecord(key=key, response="ok", tokens_used=5)

    with pytest.raises(dataclasses.FrozenInstanceError):
        key.temperature = 0.8  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        rec.response = "tampered"  # type: ignore[misc]


def test_hashing_equality_and_set_dict_deduplication() -> None:
    raw_msgs = ["user: ping"]
    k1 = make_cache_key("gpt-4o", "sys", raw_msgs, temperature=0.0)
    raw_msgs.append("mutated-after-creation")
    k2 = make_cache_key("gpt-4o", "sys", ("user: ping",), temperature=0.0)

    assert k1 == k2
    assert hash(k1) == hash(k2)
    assert len({k1, k2}) == 1

    # Línea base sin igualdad por valor no deduplica en set
    u1 = UnoptimizedPromptRecord("gpt-4o", "sys", ["user: ping"], 0.0)
    u2 = UnoptimizedPromptRecord("gpt-4o", "sys", ["user: ping"], 0.0)
    assert u1 != u2
    assert len({u1, u2}) == 2


def test_make_cache_key_accepts_generator_and_converts_to_tuple() -> None:
    key = make_cache_key("claude-3-5", "sys", (f"m{i}" for i in range(3)), temperature=0.2)
    assert key.messages == ("m0", "m1", "m2")
    assert isinstance(key.messages, tuple)


def test_ordering_of_cache_keys_and_prompt_records() -> None:
    k_a = make_cache_key("claude-haiku", "sys", ["a"], temperature=0.0)
    k_b = make_cache_key("gpt-4o", "sys", ["a"], temperature=0.0)
    k_c = make_cache_key("gpt-4o", "sys", ["b"], temperature=0.5)

    assert sorted([k_c, k_b, k_a]) == [k_a, k_b, k_c]

    r1 = PromptRecord(key=k_a, response="r1", tokens_used=10)
    r2 = PromptRecord(key=k_b, response="r2", tokens_used=20)
    assert r1 < r2


def test_slotted_footprint_is_strictly_smaller_than_regular_class() -> None:
    unoptimized = UnoptimizedPromptRecord("gpt-4o", "sys", ["hola"], 0.0)
    slotted = make_cache_key("gpt-4o", "sys", ["hola"], 0.0)

    assert hasattr(unoptimized, "__dict__")
    assert measure_footprint_bytes(slotted) < measure_footprint_bytes(unoptimized)


def test_prompt_cache_put_get_len_and_contains() -> None:
    cache = PromptCache()
    k1 = make_cache_key("gpt-4o", "sys", ["q1"])
    k2 = make_cache_key("gpt-4o", "sys", ["q2"])
    rec1 = PromptRecord(key=k1, response="ans1", tokens_used=15, tags=("v1",))

    assert len(cache) == 0
    assert k1 not in cache
    assert cache.get(k1) is None

    cache.put(rec1)
    assert len(cache) == 1
    assert k1 in cache
    assert k2 not in cache
    assert cache.get(k1) == rec1


@pytest.mark.parametrize(
    ("model", "messages", "temperature"),
    [
        ("", ["ok"], 0.0),
        ("   ", ["ok"], 0.0),
        ("gpt-4o", ["ok"], -0.1),
    ],
)
def test_cache_key_rejects_invalid_values(
    model: str, messages: list[str], temperature: float
) -> None:
    with pytest.raises(ValueError):
        make_cache_key(model, "sys", messages, temperature=temperature)


def test_cache_key_and_record_reject_bad_sequence_types_and_negative_tokens() -> None:
    with pytest.raises(TypeError):
        make_cache_key("gpt-4o", "sys", "bare-string")
    with pytest.raises(TypeError):
        make_cache_key("gpt-4o", "sys", ["ok", 42])  # type: ignore[list-item]

    valid_key = make_cache_key("gpt-4o", "sys", ["ok"])
    with pytest.raises(ValueError):
        PromptRecord(key=valid_key, response="bad", tokens_used=-1)
    with pytest.raises(TypeError):
        PromptRecord(key=valid_key, response="ok", tokens_used=1, tags="bad")  # type: ignore[arg-type]
