from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_capstone_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TrainedLoRAAdapter = mod.TrainedLoRAAdapter
CapstoneBenchmarkTask = mod.CapstoneBenchmarkTask
MultiLoRARouter = mod.MultiLoRARouter
train_domain_lora = mod.train_domain_lora
ties_merge_lora_adapters = mod.ties_merge_lora_adapters
linear_merge_lora_adapters = mod.linear_merge_lora_adapters
run_capstone_benchmark = mod.run_capstone_benchmark


def _synthetic_capstone_setup():
    # Subspace separation with directional shift (off-diagonal coding permutation vs rag block inversion)
    base_w = np.eye(12, dtype=np.float64) * 0.2
    rng = np.random.default_rng(10)

    # Coding skill rotates/couples pairs in dims 0..5 sharply away from base_w direction!
    delta_code = np.zeros((12, 12), dtype=np.float64)
    delta_code[0:6, 0:6] = np.array([
        [0.0, 2.0, 0.0, 0.0, 0.0, 0.0],
        [-2.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 2.0, 0.0, 0.0],
        [0.0, 0.0, -2.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0, 0.0, 2.0],
        [0.0, 0.0, 0.0, 0.0, -2.0, 0.0],
    ])
    w_code_target = base_w + delta_code

    # RAG skill shifts dims 6..11 orthogonally (block skew-permutation)
    delta_rag = np.zeros((12, 12), dtype=np.float64)
    delta_rag[6:12, 6:12] = np.array([
        [0.0, 2.0, 0.0, 0.0, 0.0, 0.0],
        [-2.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 2.0, 0.0, 0.0],
        [0.0, 0.0, -2.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0, 0.0, 2.0],
        [0.0, 0.0, 0.0, 0.0, -2.0, 0.0],
    ])
    w_rag_target = base_w + delta_rag

    train_code_x = rng.normal(size=(50, 12))
    train_code_x[:, 6:] *= 0.05
    train_code_y = train_code_x @ w_code_target.T

    train_rag_x = rng.normal(size=(50, 12))
    train_rag_x[:, :6] *= 0.05
    train_rag_y = train_rag_x @ w_rag_target.T

    code_ad = train_domain_lora(base_w, train_code_x, train_code_y, domain="coding_tools", rank=6, alpha=12.0, steps=160, lr=0.25, seed=1)
    rag_ad = train_domain_lora(base_w, train_rag_x, train_rag_y, domain="rag_citations", rank=6, alpha=12.0, steps=160, lr=0.25, seed=2)

    tasks = []
    for i in range(4):
        fx = np.zeros(12)
        fx[:6] = rng.normal(size=6) + 0.5
        tasks.append(CapstoneBenchmarkTask(f"code_{i}", "coding_tools", "Write patch and run test", fx, fx @ w_code_target.T))

        rx = np.zeros(12)
        rx[6:] = rng.normal(size=6) + 0.5
        tasks.append(CapstoneBenchmarkTask(f"rag_{i}", "rag_citations", "Cite evidence from source document", rx, rx @ w_rag_target.T))

        hx = np.zeros(12)
        hx[:6] = rng.normal(size=6) + 0.5
        hx[6:] = rng.normal(size=6) + 0.5
        hy = hx @ (base_w + delta_code + delta_rag).T
        tasks.append(CapstoneBenchmarkTask(f"hyb_{i}", "hybrid_code_rag", "Patch code and cite docs", hx, hy))

    return base_w, code_ad, rag_ad, tasks


def test_train_domain_lora_preserves_base_weight() -> None:
    base_w = np.eye(8) * 0.5
    base_copy = base_w.copy()
    rng = np.random.default_rng(0)
    x = rng.normal(size=(20, 8))
    y = x @ (base_w * 2.0).T
    ad = train_domain_lora(base_w, x, y, domain="coding_tools", rank=4, steps=50, lr=0.1)
    np.testing.assert_array_equal(base_w, base_copy)
    assert ad.delta_weight().shape == (8, 8)


def test_ties_preserves_orthogonal_strength_over_linear_halving() -> None:
    base = np.zeros((2, 2))
    ad1 = TrainedLoRAAdapter("c", lora_a=np.array([[1.0, 0.0]]), lora_b=np.array([[2.0], [0.0]]), alpha=1.0)
    ad2 = TrainedLoRAAdapter("r", lora_a=np.array([[0.0, 1.0]]), lora_b=np.array([[0.0], [2.0]]), alpha=1.0)

    w_lin = linear_merge_lora_adapters(base, [ad1, ad2])
    w_ties = ties_merge_lora_adapters(base, [ad1, ad2], keep_ratio=0.5, scaling=1.0)
    # Naive 50/50 averaging shrinks both orthogonal adapters in half (1.0), whereas TIES keeps full disjoint 2.0 magnitude!
    assert w_lin[0, 0] == pytest.approx(1.0)
    assert w_ties[0, 0] == pytest.approx(2.0)
    assert w_ties[1, 1] == pytest.approx(2.0)


def test_router_selects_expected_domain_on_prompt_cues() -> None:
    base = np.zeros((2, 2))
    c = TrainedLoRAAdapter("coding_tools", np.array([[1.0, 0.0]]), np.array([[1.0], [0.0]]), alpha=1.0)
    r = TrainedLoRAAdapter("rag_citations", np.array([[0.0, 1.0]]), np.array([[0.0], [1.0]]), alpha=1.0)
    router = MultiLoRARouter(base, {"coding_tools": c, "rag_citations": r}, switch_overhead_ms=3.0)
    assert router.route_domain("Fix bug in python function and test") == "coding_tools"
    assert router.route_domain("Cite exact source evidence in document") == "rag_citations"
    out = router.predict("Fix python function", np.array([5.0, 5.0]))
    np.testing.assert_allclose(out, np.array([5.0, 0.0]))


def test_capstone_benchmark_compares_all_four_strategies() -> None:
    base_w, code_ad, rag_ad, tasks = _synthetic_capstone_setup()
    report = run_capstone_benchmark(base_w, code_ad, rag_ad, tasks, ties_keep_ratio=0.5, ties_scaling=1.5)
    assert set(report.scorecards.keys()) == {"base", "linear_avg", "ties_merged", "multi_lora_router"}


def test_ties_beats_linear_avg_and_router_on_hybrid_tasks() -> None:
    base_w, code_ad, rag_ad, tasks = _synthetic_capstone_setup()
    report = run_capstone_benchmark(base_w, code_ad, rag_ad, tasks, ties_keep_ratio=0.5, ties_scaling=1.5)
    ties_card = report.scorecards["ties_merged"]
    router_card = report.scorecards["multi_lora_router"]
    base_card = report.scorecards["base"]

    assert ties_card.slice_accuracy["hybrid_code_rag"] > router_card.slice_accuracy["hybrid_code_rag"]
    assert ties_card.overall_cosine_accuracy > base_card.overall_cosine_accuracy
    assert ties_card.avg_dispatch_overhead_ms == 0.0
    assert router_card.avg_dispatch_overhead_ms > 0.0


def test_multi_lora_router_excels_on_pure_domains() -> None:
    base_w, code_ad, rag_ad, tasks = _synthetic_capstone_setup()
    pure_tasks = [t for t in tasks if t.domain != "hybrid_code_rag"]
    report = run_capstone_benchmark(base_w, code_ad, rag_ad, pure_tasks, ties_keep_ratio=0.5, ties_scaling=1.0)
    router_card = report.scorecards["multi_lora_router"]
    base_card = report.scorecards["base"]
    assert router_card.slice_accuracy["coding_tools"] > base_card.slice_accuracy["coding_tools"]
    assert router_card.slice_accuracy["rag_citations"] > base_card.slice_accuracy["rag_citations"]


def test_recommendation_selects_router_when_all_traffic_is_pure_and_ties_underweighted() -> None:
    base_w, code_ad, rag_ad, tasks = _synthetic_capstone_setup()
    pure_tasks = [t for t in tasks if t.domain != "hybrid_code_rag"]
    # With weak ties_scaling=0.2, Multi-LoRA routing decisively wins on pure domains!
    report = run_capstone_benchmark(base_w, code_ad, rag_ad, pure_tasks, ties_keep_ratio=0.5, ties_scaling=0.2)
    assert report.recommended_strategy == "multi_lora_router"


def test_recommendation_selects_ties_when_hybrid_workload_dominates() -> None:
    base_w, code_ad, rag_ad, tasks = _synthetic_capstone_setup()
    hybrid_tasks = [t for t in tasks if t.domain == "hybrid_code_rag"]
    report = run_capstone_benchmark(base_w, code_ad, rag_ad, hybrid_tasks, ties_keep_ratio=0.5, ties_scaling=1.5)
    assert report.recommended_strategy == "ties_merged"


def test_validation_guards_empty_adapters_tasks_and_bad_keep_ratio() -> None:
    base = np.eye(4)
    ad = TrainedLoRAAdapter("coding_tools", np.ones((2, 4)), np.ones((4, 2)), alpha=2.0)
    with pytest.raises(ValueError):
        ties_merge_lora_adapters(base, [])
    with pytest.raises(ValueError):
        ties_merge_lora_adapters(base, [ad], keep_ratio=0.0)
    with pytest.raises(ValueError):
        linear_merge_lora_adapters(base, [])
    with pytest.raises(ValueError):
        MultiLoRARouter(base, {})


def test_capstone_rejects_empty_tasks() -> None:
    base = np.eye(4)
    ad = TrainedLoRAAdapter("coding_tools", np.ones((2, 4)), np.ones((4, 2)), alpha=2.0)
    with pytest.raises(ValueError):
        run_capstone_benchmark(base, ad, ad, [])


def test_naive_linear_merge_baseline_still_computes_exact_mean_plus_base() -> None:
    base = np.ones((2, 2))
    ad1 = TrainedLoRAAdapter("a", np.eye(2), np.eye(2) * 2.0, alpha=2.0)  # delta = 2.0 * I
    ad2 = TrainedLoRAAdapter("b", np.eye(2), np.eye(2) * 4.0, alpha=2.0)  # delta = 4.0 * I
    merged = linear_merge_lora_adapters(base, [ad1, ad2])
    expected = base + np.eye(2) * 3.0
    np.testing.assert_allclose(merged, expected)


def test_router_falls_back_gracefully_with_single_registered_adapter() -> None:
    base = np.zeros((2, 2))
    only_rag = TrainedLoRAAdapter("rag_citations", np.eye(2), np.eye(2), alpha=2.0)
    router = MultiLoRARouter(base, {"rag_citations": only_rag})
    assert router.route_domain("Fix python test code") == "rag_citations"
