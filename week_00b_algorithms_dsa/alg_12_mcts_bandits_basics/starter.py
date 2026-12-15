"""alg_12: Multi-Armed Bandits (UCB1) y MCTS Básico (alg_12_mcts_bandits_basics).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `UCB1Bandit`, `MCTSNode` y `mcts_search`.
Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_12_mcts_bandits_basics/test_solution.py -v
"""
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
        """Inicializa el bandit con una secuencia no vacía de brazos únicos.

        Args:
            arms: Brazos disponibles (nombres de modelos, prompts, herramientas, etc.).
            c: Factor de exploración (`>= 0`, finito).

        Raises:
            ValueError: Si `arms` está vacío, contiene duplicados o `c < 0` / no finito.
        """
        raise NotImplementedError("TODO: Implementa UCB1Bandit.__init__ en starter.py")

    @property
    def total_pulls(self) -> int:
        """Número total de actualizaciones registradas entre todos los brazos."""
        raise NotImplementedError("TODO: Implementa UCB1Bandit.total_pulls en starter.py")

    @property
    def counts(self) -> dict[ArmT, int]:
        """Copia del conteo de selecciones por brazo."""
        raise NotImplementedError("TODO: Implementa UCB1Bandit.counts en starter.py")

    @property
    def values(self) -> dict[ArmT, float]:
        """Copia de la recompensa promedio estimada por brazo."""
        raise NotImplementedError("TODO: Implementa UCB1Bandit.values en starter.py")

    def select_arm(self) -> ArmT:
        """Selecciona el siguiente brazo según UCB1.

        Regla obligatoria: cualquier brazo con `count == 0` tiene prioridad infinita y debe
        seleccionarse primero en el orden original de `arms`.
        """
        raise NotImplementedError("TODO: Implementa UCB1Bandit.select_arm en starter.py")

    def update(self, arm: ArmT, reward: float) -> None:
        """Registra la recompensa observada para `arm` actualizando su media incremental."""
        raise NotImplementedError("TODO: Implementa UCB1Bandit.update en starter.py")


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
        """Valor promedio acumulado (`0.0` si `visits == 0`)."""
        raise NotImplementedError("TODO: Implementa MCTSNode.mean_value en starter.py")

    @property
    def is_fully_expanded(self) -> bool:
        """True si no quedan acciones sin expandir en este nodo."""
        raise NotImplementedError("TODO: Implementa MCTSNode.is_fully_expanded en starter.py")

    def uct_score(self, exploration_weight: float = math.sqrt(2.0)) -> float:
        """Calcula el puntaje UCT del nodo (`math.inf` si `visits == 0`)."""
        raise NotImplementedError("TODO: Implementa MCTSNode.uct_score en starter.py")

    def best_child(self, exploration_weight: float = math.sqrt(2.0)) -> MCTSNode[StateT, ActionT]:
        """Retorna el hijo con mayor `uct_score(exploration_weight)`."""
        raise NotImplementedError("TODO: Implementa MCTSNode.best_child en starter.py")


def mcts_search(
    root_state: StateT,
    legal_actions_fn: Callable[[StateT], Sequence[ActionT]],
    step_fn: Callable[[StateT, ActionT], StateT],
    rollout_fn: Callable[[StateT, random.Random], float],
    iterations: int,
    rng: random.Random | None = None,
    exploration_weight: float = math.sqrt(2.0),
) -> tuple[ActionT, MCTSNode[StateT, ActionT]]:
    """Ejecuta `iterations` simulaciones MCTS deterministas y retorna `(best_action, root)`.

    Fases por iteración:
    1. Selection: desciende con `best_child(exploration_weight)` mientras el nodo esté
       completamente expandido y tenga hijos.
    2. Expansion: si `untried_actions` no está vacío, expande la siguiente acción y baja al hijo.
    3. Simulation: evalúa `rollout_fn(leaf.state, rng)` para obtener la recompensa.
    4. Backpropagation: propaga `visits += 1` y `total_value += reward` hasta la raíz.

    Args:
        root_state: Estado inicial de decisión.
        legal_actions_fn: Retorna las acciones legales desde un estado (`[]` si es terminal).
        step_fn: Función de transición determinista `(state, action) -> next_state`.
        rollout_fn: Simulación `(state, rng) -> reward` (finita).
        iterations: Número de iteraciones MCTS (`>= 1`).
        rng: Generador `random.Random` para rollouts reproducibles (`random.Random(0)` si `None`).
        exploration_weight: Constante `c` de UCT (`>= 0`, finito).

    Returns:
        Tupla `(best_action, root)` eligiendo el hijo de `root` más visitado
        (desempate por `mean_value`).
    """
    raise NotImplementedError("TODO: Implementa mcts_search en starter.py")
