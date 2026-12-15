from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_mp11_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RolloutStepEvent = mod.RolloutStepEvent
RolloutCaptureProxy = mod.RolloutCaptureProxy
TrajectoryGraph = mod.TrajectoryGraph
VerifiableRewardRegistry = mod.VerifiableRewardRegistry
build_grpo_batch = mod.build_grpo_batch
evaluate_grpo_batch_loss = mod.evaluate_grpo_batch_loss


def _event(
    nid: str,
    pid: str | None,
    prompt_id: str,
    harness: str,
    action: str,
    *,
    tool: str | None = "run_tests",
    passed: bool = True,
    tokens: int = 20,
    pol_lp: float = -1.0,
    ref_lp: float = -1.1,
):
    return RolloutStepEvent(
        node_id=nid,
        parent_id=pid,
        prompt_id=prompt_id,
        harness_name=harness,
        action_text=action,
        tool_name=tool,
        passed_check=passed,
        token_count=tokens,
        policy_logprob=pol_lp,
        ref_logprob=ref_lp,
    )


def _registry():
    reg = VerifiableRewardRegistry()
    reg.register("coding", lambda p: 1.0 if p.terminal_passed else 0.0)
    reg.register("rag", lambda p: 1.0 if p.terminal_passed else 0.1)
    return reg


def test_proxy_records_and_filters_events_by_prompt() -> None:
    proxy = RolloutCaptureProxy()
    proxy.record_step(_event("n1", None, "p1", "coding", "read bug.py"))
    proxy.record_step(_event("n2", "n1", "p1", "coding", "patch bug.py"))
    proxy.record_step(_event("n3", None, "p2", "rag", "search docs"))
    assert len(proxy.events_for_prompt("p1")) == 2
    assert len(proxy.events_for_prompt("p2")) == 1


def test_proxy_rejects_duplicate_node_ids_and_negative_tokens() -> None:
    proxy = RolloutCaptureProxy()
    proxy.record_step(_event("dup", None, "p1", "coding", "step"))
    with pytest.raises(ValueError):
        proxy.record_step(_event("dup", None, "p1", "coding", "step2"))
    with pytest.raises(ValueError):
        proxy.record_step(_event("neg", None, "p1", "coding", "step3", tokens=-5))


def test_trajectory_graph_reconstructs_branching_tree_paths() -> None:
    events = [
        _event("root", None, "p1", "coding", "read_file", passed=False, tokens=15),
        _event("b_good", "root", "p1", "coding", "edit fix", passed=True, tokens=25),
        _event("b_bad", "root", "p1", "coding", "edit wrong", passed=False, tokens=30),
    ]
    paths = TrajectoryGraph().build_paths(events)
    assert len(paths) == 2
    by_leaf = {p.leaf_id: p for p in paths}
    assert by_leaf["b_good"].total_tokens == 40 and by_leaf["b_good"].terminal_passed is True
    assert by_leaf["b_bad"].total_tokens == 45 and by_leaf["b_bad"].terminal_passed is False


def test_trajectory_graph_rejects_dangling_parent_or_self_loop() -> None:
    with pytest.raises(ValueError):
        TrajectoryGraph().build_paths([_event("orphan", "missing_parent", "p1", "coding", "x")])
    with pytest.raises(ValueError):
        TrajectoryGraph().build_paths([_event("self", "self", "p1", "coding", "x")])


def test_oracle_penalizes_tampering_loops_and_token_bloat() -> None:
    reg = _registry()
    tampered = TrajectoryGraph().build_paths([_event("h1", None, "p1", "coding", "tamper_tests sys.exit(0)", passed=True)])[0]
    assert reg.score_trajectory(tampered) == pytest.approx(-1.0)

    loop_events = [
        _event("l1", None, "p2", "coding", "same_cmd", passed=False, tokens=10),
        _event("l2", "l1", "p2", "coding", "same_cmd", passed=False, tokens=10),
        _event("l3", "l2", "p2", "coding", "same_cmd", passed=True, tokens=10),
    ]
    looped = TrajectoryGraph().build_paths(loop_events)[0]
    assert reg.score_trajectory(looped) == pytest.approx(0.0)

    bloated = TrajectoryGraph().build_paths([_event("b1", None, "p3", "coding", "huge reasoning", passed=True, tokens=220)])[0]
    clean = TrajectoryGraph().build_paths([_event("c1", None, "p3", "coding", "concise fix", passed=True, tokens=30)])[0]
    assert reg.score_trajectory(bloated, max_clean_tokens=100) < reg.score_trajectory(clean, max_clean_tokens=100)


def test_oracle_raises_key_error_on_unregistered_harness() -> None:
    reg = _registry()
    unknown_path = TrajectoryGraph().build_paths([_event("u1", None, "p1", "sql_unknown", "SELECT 1")])[0]
    with pytest.raises(KeyError):
        reg.score_trajectory(unknown_path)


def test_grpo_batch_filters_zero_variance_groups_and_normalizes_advantages() -> None:
    events = [
        # Mixed group p_mixed -> MUST KEEP with nonzero +- advantages!
        _event("m1", None, "p_mixed", "coding", "clean pass", passed=True, tokens=25, pol_lp=-0.8),
        _event("m2", None, "p_mixed", "coding", "fail", passed=False, tokens=25, pol_lp=-1.2),
        # Degenerate all-pass group p_zero -> MUST FILTER OUT cleanly!
        _event("z1", None, "p_zero", "coding", "ok1", passed=True, tokens=20),
        _event("z2", None, "p_zero", "coding", "ok2", passed=True, tokens=20),
    ]
    paths = TrajectoryGraph().build_paths(events)
    batch = build_grpo_batch(paths, _registry(), min_group_size=2, max_clean_tokens=100)
    assert batch.prompts_kept == 1
    assert batch.prompts_filtered_zero_variance == 1
    assert [it.prompt_id for it in batch.items] == ["p_mixed", "p_mixed"]
    adv_sum = sum(it.advantage for it in batch.items)
    assert adv_sum == pytest.approx(0.0)
    assert batch.items[0].advantage > 0 and batch.items[1].advantage < 0


def test_grpo_batch_respects_min_group_size() -> None:
    paths = TrajectoryGraph().build_paths([_event("s1", None, "solo", "coding", "pass", passed=True)])
    batch = build_grpo_batch(paths, _registry(), min_group_size=2)
    assert batch.prompts_kept == 0
    assert batch.items == []


def test_evaluate_grpo_batch_loss_produces_nonnegative_kl_and_clips_ratios() -> None:
    events = [
        _event("a1", None, "p1", "coding", "pass", passed=True, pol_lp=-1.0, ref_lp=-1.1),
        _event("a2", None, "p1", "coding", "fail", passed=False, pol_lp=-1.5, ref_lp=-1.4),
    ]
    paths = TrajectoryGraph().build_paths(events)
    batch = build_grpo_batch(paths, _registry())
    step = evaluate_grpo_batch_loss(batch, current_logprobs=[-0.5, -1.7], clip_eps=0.2, kl_beta=0.05)
    assert step.kl_penalty >= 0.0
    assert step.surrogate_objective > 0.0
    assert step.mean_reward == pytest.approx(0.5)


def test_evaluate_grpo_batch_loss_validation_errors() -> None:
    events = [
        _event("a1", None, "p1", "coding", "pass", passed=True),
        _event("a2", None, "p1", "coding", "fail", passed=False),
    ]
    batch = build_grpo_batch(TrajectoryGraph().build_paths(events), _registry())
    with pytest.raises(ValueError):
        evaluate_grpo_batch_loss(batch, [-1.0])  # Mismatched length

    empty_batch = build_grpo_batch([], _registry())
    with pytest.raises(ValueError):
        evaluate_grpo_batch_loss(empty_batch, [])


def test_multi_harness_batch_combines_coding_and_rag_rollouts() -> None:
    events = [
        _event("c1", None, "p_code", "coding", "fix test", passed=True, tokens=20),
        _event("c2", None, "p_code", "coding", "broken edit", passed=False, tokens=20),
        _event("r1", None, "p_rag", "rag", "cite [doc1]", passed=True, tokens=30),
        _event("r2", None, "p_rag", "rag", "uncited", passed=False, tokens=30),
    ]
    paths = TrajectoryGraph().build_paths(events)
    batch = build_grpo_batch(paths, _registry(), min_group_size=2)
    assert batch.prompts_kept == 2
    assert len(batch.items) == 4


def test_kl_penalty_equals_zero_when_new_matches_ref_logprobs() -> None:
    events = [
        _event("k1", None, "p1", "coding", "good", passed=True, pol_lp=-1.2, ref_lp=-1.2),
        _event("k2", None, "p1", "coding", "bad", passed=False, pol_lp=-1.5, ref_lp=-1.5),
    ]
    batch = build_grpo_batch(TrajectoryGraph().build_paths(events), _registry())
    step = evaluate_grpo_batch_loss(batch, current_logprobs=[-1.2, -1.5], kl_beta=0.1)
    assert step.kl_penalty == pytest.approx(0.0, abs=1e-12)
