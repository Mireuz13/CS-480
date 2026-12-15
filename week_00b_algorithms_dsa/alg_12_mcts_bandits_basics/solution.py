"""Solución de referencia para alg_12: Multi-Armed Bandits (UCB1) y MCTS Básico."""
from __future__ import annotations

import math
import random
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass, field
from typing import Generic, TypeVar

ArmT = TypeVar("ArmT", bound=Hashable)
StateT = TypeVar("StateT")
ActionT = TypeVar("ActionT", bound=Hashable)


class UCB1Bandit(Generic[ArmT]):
    """Bandit multi-brazo determinista guiado por Upper Confidence Bound (UCB1)."""

    def __init__(self, arms: Sequence[ArmT], c: float = math.sqrt(2.0)) -> None:
        arms_tuple = tuple(arms)
        if not arms_tuple:
            raise ValueError("arms must not be empty.")
        if len(set(arms_tuple)) != len(arms_tuple):
            raise ValueError("arms must not contain duplicates.")
        if isinstance(c, bool) or not math.isfinite(c) or c < 0.0:
            raise ValueError(f"c must be finite and >= 0, got {c!r}.")

        self._arms: tuple[ArmT, ...] = arms_tuple
        self._c = float(c)
        self._counts: dict[ArmT, int] = {arm: 0 for arm in arms_tuple}
        self._values: dict[ArmT, float] = {arm: 0.0 for arm in arms_tuple}
        self._total_pulls = 0

    @property
    def total_pulls(self) -> int:
        return self._total_pulls

    @property
    def counts(self) -> dict[ArmT, int]:
        return dict(self._counts)

    @property
    def values(self) -> dict[ArmT, float]:
        return dict(self._values)

    def select_arm(self) -> ArmT:
        """Selecciona brazos no visitados primero; luego maximiza UCB1."""
        for arm in self._arms:
            if self._counts[arm] == 0:
                return arm

        log_total = math.log(self._total_pulls)
        best_arm = self._arms[0]
        best_score = -math.inf
        for arm in self._arms:
            score = self._values[arm] + self._c * math.sqrt(log_total / self._counts[arm])
            if score > best_score:
                best_score = score
                best_arm = arm
        return best_arm

    def update(self, arm: ArmT, reward: float) -> None:
        """Registra una recompensa finita para `arm` actualizando su media incremental."""
        if arm not in self._counts:
            raise ValueError(f"Unknown arm: {arm!r}.")
        if isinstance(reward, bool) or not math.isfinite(reward):
            raise ValueError(f"reward must be finite, got {reward!r}.")

        self._counts[arm] += 1
        self._total_pulls += 1
        count = self._counts[arm]
        self._values[arm] += (float(reward) - self._values[arm]) / count


@dataclass(slots=True)
class MCTSNode(Generic[StateT, ActionT]):
    """Nodo del árbol de búsqueda Monte Carlo (MCTS)."""

    state: StateT
    parent: MCTSNode[StateT, ActionT] | None = None
    action: ActionT | None = None
    untried_actions: list[ActionT] = field(default_factory=list)
    children: dict[ActionT, MCTSNode[StateT, ActionT]] = field(default_factory=dict)
    visits: int = 0
    total_value: float = 0.0

    @property
    def mean_value(self) -> float:
        if self.visits == 0:
            return 0.0
        return self.total_value / self.visits

    @property
    def is_fully_expanded(self) -> bool:
        return len(self.untried_actions) == 0

    def uct_score(self, exploration_weight: float = math.sqrt(2.0)) -> float:
        if isinstance(exploration_weight, bool) or not math.isfinite(exploration_weight) or exploration_weight < 0.0:
            raise ValueError(f"exploration_weight must be finite and >= 0, got {exploration_weight!r}.")
        if self.visits == 0:
            return math.inf
        parent_visits = self.parent.visits if self.parent is not None else self.visits
        return self.mean_value + exploration_weight * math.sqrt(
            math.log(max(1, parent_visits)) / self.visits
        )

    def best_child(self, exploration_weight: float = math.sqrt(2.0)) -> MCTSNode[StateT, ActionT]:
        if not self.children:
            raise ValueError("Cannot select best_child from a node with no children.")
        return max(self.children.values(), key=lambda child: child.uct_score(exploration_weight))


def mcts_search(
    root_state: StateT,
    legal_actions_fn: Callable[[StateT], Sequence[ActionT]],
    step_fn: Callable[[StateT, ActionT], StateT],
    rollout_fn: Callable[[StateT, random.Random], float],
    iterations: int,
    rng: random.Random | None = None,
    exploration_weight: float = math.sqrt(2.0),
) -> tuple[ActionT, MCTSNode[StateT, ActionT]]:
    """Ejecuta `iterations` simulaciones MCTS deterministas y retorna `(best_action, root)`."""
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations <= 0:
        raise ValueError(f"iterations must be an int > 0, got {iterations!r}.")
    if (
        isinstance(exploration_weight, bool)
        or not math.isfinite(exploration_weight)
        or exploration_weight < 0.0
    ):
        raise ValueError(
            f"exploration_weight must be finite and >= 0, got {exploration_weight!r}."
        )

    local_rng = rng if rng is not None else random.Random(0)
    root_actions = list(legal_actions_fn(root_state))
    if not root_actions:
        raise ValueError("root_state has no legal actions.")

    root: MCTSNode[StateT, ActionT] = MCTSNode(state=root_state, untried_actions=root_actions)

    for _ in range(iterations):
        # 1. Selection
        node = root
        while node.is_fully_expanded and node.children:
            node = node.best_child(exploration_weight)

        # 2. Expansion
        if node.untried_actions:
            action = node.untried_actions.pop(0)
            next_state = step_fn(node.state, action)
            child: MCTSNode[StateT, ActionT] = MCTSNode(
                state=next_state,
                parent=node,
                action=action,
                untried_actions=list(legal_actions_fn(next_state)),
            )
            node.children[action] = child
            node = child

        # 3. Simulation (Rollout)
        reward = float(rollout_fn(node.state, local_rng))
        if not math.isfinite(reward):
            raise ValueError(f"rollout_fn returned non-finite reward {reward!r}.")

        # 4. Backpropagation
        curr: MCTSNode[StateT, ActionT] | None = node
        while curr is not None:
            curr.visits += 1
            curr.total_value += reward
            curr = curr.parent

    best = max(root.children.values(), key=lambda c: (c.visits, c.mean_value))
    assert best.action is not None
    return (best.action, root)
