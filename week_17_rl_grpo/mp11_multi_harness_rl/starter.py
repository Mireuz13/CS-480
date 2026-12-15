from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any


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

    def record_step(self, event: RolloutStepEvent) -> None:
        """Validate uniqueness and append intercepted rollout step."""
        raise NotImplementedError("Implement unique-ID rollout step capture.")

    def events_for_prompt(self, prompt_id: str) -> list[RolloutStepEvent]:
        """Return captured steps filtered by prompt_id."""
        raise NotImplementedError("Implement prompt-filtered event getter.")


class TrajectoryGraph:
    """DAG/tree builder reconstructing full root-to-leaf rollouts from step events."""

    def build_paths(self, events: Sequence[RolloutStepEvent]) -> list[TrajectoryPath]:
        """Link parent_id -> node_id chains into root-to-leaf TrajectoryPaths."""
        raise NotImplementedError("Implement parent-child trajectory path reconstruction.")


class VerifiableRewardRegistry:
    """Registry scoring trajectories cleanly per harness with anti-gaming safeguards."""

    def register(self, harness_name: str, reward_fn: HarnessRewardFn) -> None:
        """Register deterministic verifier for one harness domain."""
        raise NotImplementedError("Implement harness oracle registration.")

    def score_trajectory(
        self,
        path: TrajectoryPath,
        *,
        max_clean_tokens: int = 120,
    ) -> float:
        """Compute bounded verifiable reward minus anti-bloat/anti-hack penalties."""
        raise NotImplementedError("Implement anti-gaming trajectory reward computation.")


def build_grpo_batch(
    paths: Sequence[TrajectoryPath],
    registry: VerifiableRewardRegistry,
    *,
    min_group_size: int = 2,
    max_clean_tokens: int = 120,
) -> GRPOBatch:
    """Group trajectories by prompt_id, score, filter zero-variance groups, and normalize advantages."""
    raise NotImplementedError("Implement dynamically filtered GRPO batch builder.")


def evaluate_grpo_batch_loss(
    batch: GRPOBatch,
    current_logprobs: Sequence[float],
    *,
    clip_eps: float = 0.2,
    kl_beta: float = 0.04,
) -> GRPOStepResult:
    """Compute clipped GRPO policy objective and non-negative Schulman K3 KL penalty."""
    raise NotImplementedError("Implement vectorized GRPO objective and K3 KL computation.")
