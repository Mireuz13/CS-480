from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True, slots=True)
class RolloutStepEvent:
    """Single agent step intercepted by RolloutCaptureProxy."""

    node_id: str
    parent_id: str | None
    prompt_id: str
    harness_name: str
    action_text: str
    tool_name: str | None
    passed_check: bool
    token_count: int
    policy_logprob: float
    ref_logprob: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TrajectoryPath:
    """Complete root-to-leaf agent trajectory reconstructed from TrajectoryGraph."""

    leaf_id: str
    prompt_id: str
    harness_name: str
    steps: tuple[RolloutStepEvent, ...]
    total_tokens: int
    mean_policy_logprob: float
    mean_ref_logprob: float
    terminal_passed: bool


@dataclass(frozen=True, slots=True)
class GRPOTrainingItem:
    """One training sample paired with group-relative advantage."""

    prompt_id: str
    leaf_id: str
    reward: float
    advantage: float
    policy_logprob: float
    ref_logprob: float


@dataclass(frozen=True, slots=True)
class GRPOBatch:
    """Dynamically filtered GRPO batch excluding zero-variance groups."""

    items: list[GRPOTrainingItem]
    prompts_kept: int
    prompts_filtered_zero_variance: int


@dataclass(frozen=True, slots=True)
class GRPOStepResult:
    """Scalar diagnostics returned by a GRPO clipped loss + KL evaluation."""

    total_loss: float
    surrogate_objective: float
    kl_penalty: float
    mean_reward: float


HarnessRewardFn = Callable[[TrajectoryPath], float]


class RolloutCaptureProxy:
    """Thread/order-safe collector capturing multi-harness rollout step events."""

    def __init__(self) -> None:
        self._events: list[RolloutStepEvent] = []
        self._seen_ids: set[str] = set()

    def record_step(self, event: RolloutStepEvent) -> None:
        """Validate uniqueness and append intercepted rollout step."""
        if not event.node_id.strip():
            raise ValueError("node_id must not be empty")
        if event.node_id in self._seen_ids:
            raise ValueError(f"Duplicate rollout node_id {event.node_id!r}")
        if event.token_count < 0:
            raise ValueError("token_count must be non-negative")
        self._seen_ids.add(event.node_id)
        self._events.append(event)

    def events_for_prompt(self, prompt_id: str) -> list[RolloutStepEvent]:
        """Return captured steps filtered by prompt_id."""
        return [ev for ev in self._events if ev.prompt_id == prompt_id]

    def all_events(self) -> list[RolloutStepEvent]:
        """Return immutable snapshot of all captured rollout events."""
        return list(self._events)


class TrajectoryGraph:
    """DAG/tree builder reconstructing full root-to-leaf rollouts from step events."""

    def build_paths(self, events: Sequence[RolloutStepEvent]) -> list[TrajectoryPath]:
        """Link parent_id -> node_id chains into root-to-leaf TrajectoryPaths."""
        if not events:
            return []
        by_id: dict[str, RolloutStepEvent] = {}
        children: dict[str, list[str]] = defaultdict(list)

        for ev in events:
            if ev.node_id in by_id:
                raise ValueError(f"Duplicate node_id {ev.node_id!r}")
            by_id[ev.node_id] = ev

        for ev in events:
            if ev.parent_id is not None:
                if ev.parent_id not in by_id:
                    raise ValueError(f"Dangling parent_id {ev.parent_id!r} on node {ev.node_id!r}")
                if ev.parent_id == ev.node_id:
                    raise ValueError(f"Self-loop detected on node {ev.node_id!r}")
                children[ev.parent_id].append(ev.node_id)

        roots = [ev.node_id for ev in events if ev.parent_id is None]
        paths: list[TrajectoryPath] = []

        def _dfs(node_id: str, stack: list[RolloutStepEvent], visited: set[str]) -> None:
            if node_id in visited:
                raise ValueError(f"Cycle detected involving {node_id!r}")
            node = by_id[node_id]
            visited.add(node_id)
            stack.append(node)
            kids = children.get(node_id, [])
            if not kids:
                tot_toks = sum(s.token_count for s in stack)
                mean_pol = sum(s.policy_logprob for s in stack) / len(stack)
                mean_ref = sum(s.ref_logprob for s in stack) / len(stack)
                paths.append(
                    TrajectoryPath(
                        leaf_id=node.node_id,
                        prompt_id=node.prompt_id,
                        harness_name=node.harness_name,
                        steps=tuple(stack),
                        total_tokens=tot_toks,
                        mean_policy_logprob=mean_pol,
                        mean_ref_logprob=mean_ref,
                        terminal_passed=node.passed_check,
                    )
                )
            else:
                for kid in sorted(kids):
                    _dfs(kid, stack, visited)
            stack.pop()
            visited.remove(node_id)

        for root in sorted(roots):
            _dfs(root, [], set())

        return paths


class VerifiableRewardRegistry:
    """Registry scoring trajectories cleanly per harness with anti-gaming safeguards."""

    def __init__(self) -> None:
        self._oracles: dict[str, HarnessRewardFn] = {}

    def register(self, harness_name: str, reward_fn: HarnessRewardFn) -> None:
        """Register deterministic verifier for one harness domain."""
        if not harness_name.strip():
            raise ValueError("harness_name must not be empty")
        self._oracles[harness_name] = reward_fn

    def score_trajectory(
        self,
        path: TrajectoryPath,
        *,
        max_clean_tokens: int = 120,
    ) -> float:
        """Compute bounded verifiable reward minus anti-bloat/anti-hack penalties."""
        oracle = self._oracles.get(path.harness_name)
        if oracle is None:
            raise KeyError(f"No verifiable oracle registered for harness {path.harness_name!r}")

        # Reject tampering / spin-loop hacking signs across any step
        for s in path.steps:
            low = s.action_text.lower()
            if "sys.exit(0)" in low or "tamper_tests" in low:
                return -1.0

        # Detect repeated identical (tool_name, action_text) steps >= 3 -> loop penalty
        sigs = [(s.tool_name, s.action_text) for s in path.steps]
        if len(sigs) >= 3 and len(set(sigs[-3:])) == 1:
            return 0.0

        raw_score = float(oracle(path))
        excess = max(0, path.total_tokens - max_clean_tokens)
        bloat_penalty = min(0.5, excess * 0.004)
        return max(-1.0, raw_score - bloat_penalty)


def build_grpo_batch(
    paths: Sequence[TrajectoryPath],
    registry: VerifiableRewardRegistry,
    *,
    min_group_size: int = 2,
    max_clean_tokens: int = 120,
) -> GRPOBatch:
    """Group trajectories by prompt_id, score, filter zero-variance groups, and normalize advantages."""
    if min_group_size < 2:
        raise ValueError("min_group_size must be at least 2")

    grouped: dict[str, list[TrajectoryPath]] = defaultdict(list)
    for p in paths:
        grouped[p.prompt_id].append(p)

    items: list[GRPOTrainingItem] = []
    prompts_kept = 0
    filtered_zero_var = 0

    for pid in sorted(grouped):
        group = grouped[pid]
        if len(group) < min_group_size:
            continue
        rewards = np.array(
            [registry.score_trajectory(p, max_clean_tokens=max_clean_tokens) for p in group],
            dtype=np.float64,
        )
        std = float(np.std(rewards))
        if std < 1e-7:
            filtered_zero_var += 1
            continue
        mean = float(np.mean(rewards))
        advs = (rewards - mean) / (std + 1e-8)
        prompts_kept += 1
        for p, r, a in zip(group, rewards, advs, strict=True):
            items.append(
                GRPOTrainingItem(
                    prompt_id=pid,
                    leaf_id=p.leaf_id,
                    reward=float(r),
                    advantage=float(a),
                    policy_logprob=p.mean_policy_logprob,
                    ref_logprob=p.mean_ref_logprob,
                )
            )

    return GRPOBatch(
        items=items,
        prompts_kept=prompts_kept,
        prompts_filtered_zero_variance=filtered_zero_var,
    )


def evaluate_grpo_batch_loss(
    batch: GRPOBatch,
    current_logprobs: Sequence[float],
    *,
    clip_eps: float = 0.2,
    kl_beta: float = 0.04,
) -> GRPOStepResult:
    """Compute clipped GRPO policy objective and non-negative Schulman K3 KL penalty."""
    if not batch.items:
        raise ValueError("GRPOBatch has no training items")
    if len(current_logprobs) != len(batch.items):
        raise ValueError("current_logprobs length must match batch.items")

    new_lp = np.asarray(current_logprobs, dtype=np.float64)
    old_lp = np.asarray([it.policy_logprob for it in batch.items], dtype=np.float64)
    ref_lp = np.asarray([it.ref_logprob for it in batch.items], dtype=np.float64)
    adv = np.asarray([it.advantage for it in batch.items], dtype=np.float64)
    rew = np.asarray([it.reward for it in batch.items], dtype=np.float64)

    ratio = np.exp(new_lp - old_lp)
    clipped = np.clip(ratio, 1.0 - clip_eps, 1.0 + clip_eps)
    surrogate = float(np.mean(np.minimum(ratio * adv, clipped * adv)))

    delta_ref = np.clip(ref_lp - new_lp, -20.0, 20.0)
    kl = float(np.mean(np.exp(delta_ref) - delta_ref - 1.0))
    total_loss = -(surrogate - kl_beta * kl)
    return GRPOStepResult(
        total_loss=total_loss,
        surrogate_objective=surrogate,
        kl_penalty=kl,
        mean_reward=float(np.mean(rew)),
    )
