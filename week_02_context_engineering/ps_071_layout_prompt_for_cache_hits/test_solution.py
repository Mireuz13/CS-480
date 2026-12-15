"""Suite determinista pytest para #71: Lay Out the Prompt So the Cache Hits.

Por defecto importa `starter.py` (para el estudiante, con layout 0% cache hit).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import copy
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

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
PromptExample = mod.PromptExample
PromptRequest = mod.PromptRequest
CacheLookupStats = mod.CacheLookupStats
CacheSimulationReport = mod.CacheSimulationReport
PrefixKVCacheSimulator = mod.PrefixKVCacheSimulator
tokenize_for_cache = mod.tokenize_for_cache
canonicalize_tools = mod.canonicalize_tools
extract_static_prefix = mod.extract_static_prefix
build_cached_prompt = mod.build_cached_prompt
simulate_cache_workload = mod.simulate_cache_workload


_SYSTEM_INSTRUCTIONS = (
    "You are a production reliability engineering assistant for distributed cloud services. "
    "Always verify database schema constraints, latency budgets, rollback procedures, "
    "idempotency keys, circuit breaker thresholds, and strict JSON formatting rules. "
    "Never invent metrics or execute destructive operations without explicit confirmation. "
    "Cite exact service names, SLA bounds, error budgets, and observability dashboards when answering. "
) * 6

_TOOLS: list[dict[str, Any]] = [
    {
        "name": f"service_tool_{idx:02d}",
        "description": (
            f"Inspect telemetry, latency percentiles, and deployment state for cluster shard {idx:02d}."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "cluster_id": {"type": "string", "description": "Target production cluster identifier"},
                "window_minutes": {"type": "integer", "description": "Lookback horizon in minutes"},
                "include_traces": {"type": "boolean", "description": "Attach sampled trace spans"},
            },
            "required": ["cluster_id", "window_minutes"],
        },
    }
    for idx in range(8)
]

_BASE_EXAMPLES = tuple(
    PromptExample(
        input_text=f"Diagnose p99 latency spike on shard-{i} after release v2.{i}.0",
        output_text=f'{{"root_cause": "pool_saturation", "shard": "shard-{i}", "action": "scale_pool"}}',
    )
    for i in range(4)
)


def _make_request(
    idx: int,
    *,
    tools: list[dict[str, Any]] | None = None,
    history: tuple[dict[str, str], ...] = (),
    system_instructions: str = _SYSTEM_INSTRUCTIONS,
) -> Any:
    return PromptRequest(
        system_instructions=system_instructions,
        tools=_TOOLS if tools is None else tools,
        base_examples=_BASE_EXAMPLES,
        conversation_history=history,
        timestamp=f"2026-12-14T04:{idx:02d}:19Z",
        request_id=f"req-{idx:04d}-abcd",
        user_name=f"engineer_{idx}",
        dynamic_context=f"alert_count={idx % 5}",
        user_query=f"Check error rate on shard {idx}",
    )


def test_prompt_contains_all_required_sections_and_data() -> None:
    req = _make_request(
        7,
        history=({"role": "user", "content": "Prior check passed"},),
    )
    rendered = build_cached_prompt(req)
    assert "production reliability engineering assistant" in rendered
    assert "service_tool_00" in rendered
    assert "service_tool_07" in rendered
    assert "Diagnose p99 latency spike on shard-0" in rendered
    assert "Prior check passed" in rendered
    assert "2026-12-14T04:07:19Z" in rendered
    assert "req-0007-abcd" in rendered
    assert "engineer_7" in rendered
    assert "Check error rate on shard 7" in rendered


def test_canonicalize_tools_does_not_mutate_and_preserves_tools() -> None:
    original = copy.deepcopy(_TOOLS)
    result = canonicalize_tools(_TOOLS)
    assert _TOOLS == original
    assert {t["name"] for t in result} == {t["name"] for t in _TOOLS}


def test_kv_cache_simulator_mechanics_and_validation() -> None:
    sim = PrefixKVCacheSimulator(block_size=8, min_cache_tokens=16)
    prefix = "alpha beta gamma delta epsilon zeta eta theta " * 4  # 32 tokens
    r1 = sim.lookup_and_insert(prefix + "user_one query_one")
    r2 = sim.lookup_and_insert(prefix + "user_two query_two")
    assert r1.cached_tokens == 0
    assert r2.cached_tokens == 32
    assert r2.hit_rate > 0.8

    sim.reset()
    r3 = sim.lookup_and_insert(prefix + "user_two query_two")
    assert r3.cached_tokens == 0

    with pytest.raises(ValueError):
        PrefixKVCacheSimulator(block_size=0)


@pytest.mark.optimize
def test_optimize_varying_metadata_achieves_high_cache_hit_rate() -> None:
    requests = [_make_request(i) for i in range(15)]
    report = simulate_cache_workload(requests)

    assert report.per_request[0].cached_tokens == 0
    assert report.warm_hit_rate >= 0.90
    assert report.overall_hit_rate >= 0.85


@pytest.mark.optimize
def test_optimize_shuffled_tools_and_dict_keys_preserve_identical_prefix() -> None:
    requests: list[Any] = []
    for i in range(10):
        # Rotar herramientas e invertir claves internas de los dicts en cada petición
        rotated = [_TOOLS[(j + i) % len(_TOOLS)] for j in range(len(_TOOLS))]
        if i % 2 == 1:
            rotated = [
                {
                    "parameters": {
                        "required": tool["parameters"]["required"],
                        "properties": dict(reversed(list(tool["parameters"]["properties"].items()))),
                        "type": tool["parameters"]["type"],
                    },
                    "description": tool["description"],
                    "name": tool["name"],
                }
                for tool in rotated
            ]
        requests.append(_make_request(i, tools=rotated))

    prefixes = [extract_static_prefix(req) for req in requests]
    assert len(set(prefixes)) == 1

    report = simulate_cache_workload(requests)
    assert report.warm_hit_rate >= 0.90


@pytest.mark.optimize
def test_optimize_multiturn_append_only_history_grows_cached_tokens() -> None:
    turns = [
        {"role": "user", "content": "Inspect primary replica lag and replication slots " * 5},
        {"role": "assistant", "content": "Replication lag is 180ms across two active slots " * 5},
        {"role": "user", "content": "Verify WAL archive throughput and checkpoint frequency " * 5},
        {"role": "assistant", "content": "WAL archiving is healthy at 42 MB/s with zero stalls " * 5},
    ]
    requests = [
        _make_request(1, history=()),
        _make_request(2, history=tuple(turns[:2])),
        _make_request(3, history=tuple(turns[:4])),
    ]
    report = simulate_cache_workload(requests)
    c0, c1, c2 = [s.cached_tokens for s in report.per_request]
    assert c0 == 0
    assert c1 > 0
    assert c2 > c1


@pytest.mark.optimize
def test_optimize_effective_token_cost_reduction() -> None:
    requests = [_make_request(i) for i in range(20)]
    report = simulate_cache_workload(requests, cached_token_weight=0.1)
    assert report.effective_cost_ratio <= 0.25


@pytest.mark.optimize
def test_optimize_static_prefix_matches_prompt_start_and_excludes_volatile_fields() -> None:
    req_a = _make_request(1)
    req_b = _make_request(2)
    prefix_a = extract_static_prefix(req_a)
    prefix_b = extract_static_prefix(req_b)

    assert prefix_a == prefix_b
    assert "2026-12-14T04:01:19Z" not in prefix_a
    assert "req-0001-abcd" not in prefix_a
    assert "engineer_1" not in prefix_a
    assert build_cached_prompt(req_a).startswith(prefix_a)
    assert build_cached_prompt(req_b).startswith(prefix_b)


def test_empty_optional_sections_layout_works_cleanly() -> None:
    req = PromptRequest(
        system_instructions="Only base rules.",
        tools=(),
        base_examples=(),
        conversation_history=(),
        timestamp="2026-12-14T00:00:00Z",
        request_id="req-empty",
        user_name="alice",
        user_query="Ping?",
    )
    rendered = build_cached_prompt(req)
    assert "Only base rules." in rendered
    assert "Ping?" in rendered


def test_changed_system_instructions_invalidates_cache_cleanly() -> None:
    req1 = _make_request(1, system_instructions=_SYSTEM_INSTRUCTIONS)
    req2 = _make_request(2, system_instructions="Completely rewritten system prompt. " * 20)
    report = simulate_cache_workload([req1, req2])
    assert report.per_request[1].cached_tokens == 0
