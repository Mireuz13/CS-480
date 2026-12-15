# `alg_12` — Multi-Armed Bandits (UCB1) y MCTS Básico (`alg_12_mcts_bandits_basics`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar `UCB1Bandit` (equilibrio exploración vs. explotación) y el esqueleto determinista de búsqueda en árbol **Monte Carlo Tree Search** (`MCTSNode` + `mcts_search`) usando `random.Random(seed)`.

## ¿Qué se rompe en producción sin esto?
Un router de prompts o modelos puramente codicioso (*greedy*) que se queda con el primer brazo que tuvo una buena muestra inicial jamás descubre alternativas superiores; inversamente, explorar al azar desperdicia presupuesto de inferencia en acciones malas en lugar de concentrar rollouts en ramas prometedoras.

```text
  UCB1(a) = media(a) + c * sqrt(ln(N) / n_a)     (n_a == 0  ──▶  prioridad +∞)

  Ciclo MCTS (por iteración):
    [1. Selection (UCT)] ──▶ [2. Expansion] ──▶ [3. Rollout (rng)] ──▶ [4. Backprop (+1 visit, +reward)]
```

## Contrato de Clases y Funciones (`starter.py`)

1. `UCB1Bandit(arms: Sequence[ArmT], c: float = math.sqrt(2.0))`
   - Valida que `arms` no esté vacío, no tenga duplicados y `c >= 0` finito (sino `ValueError`).
   - `select_arm() -> ArmT`: prioriza brazos no visitados (`count == 0`, prioridad infinita) en el orden original de `arms`; luego selecciona el brazo que maximiza $\bar{x}_a + c\sqrt{\ln N / n_a}$.
   - `update(arm: ArmT, reward: float) -> None`: valida que `arm` pertenezca al bandit y `reward` sea finito; actualiza conteo y media incremental.
   - Propiedades `counts`, `values` y `total_pulls`.

2. `MCTSNode` (dataclass con `state`, `parent`, `action`, `untried_actions`, `children`, `visits`, `total_value`):
   - `mean_value` (`@property -> float`): `0.0` si `visits == 0`, sino `total_value / visits`.
   - `is_fully_expanded` (`@property -> bool`): `len(untried_actions) == 0`.
   - `uct_score(exploration_weight: float = math.sqrt(2.0)) -> float`: `+inf` si `visits == 0`; sino `mean_value + exploration_weight * sqrt(ln(parent_visits) / visits)`.
   - `best_child(exploration_weight: float = math.sqrt(2.0)) -> MCTSNode`: retorna el hijo con mayor `uct_score` (o `ValueError` si no hay hijos).

3. `mcts_search(root_state, legal_actions_fn, step_fn, rollout_fn, iterations, rng=None, exploration_weight=math.sqrt(2.0)) -> tuple[ActionT, MCTSNode[StateT, ActionT]]`
   - Ejecuta `iterations` ciclos completos de *Selection → Expansion → Simulation (`rollout_fn(state, rng)`) → Backpropagation*.
   - Lanza `ValueError` si `iterations <= 0`, `exploration_weight < 0` o `root_state` no tiene acciones legales.
   - Usa `rng` (`random.Random(0)` por defecto) para reproducibilidad determinista y retorna `(best_action, root)` eligiendo la acción hija de `root` más visitada (desempate por `mean_value`).

## Casos Borde que tu Código Debe Resistir
- Brazos de `UCB1Bandit` aún no explorados deben probarse exactamente una vez cada uno antes de aplicar la fórmula UCB1.
- Nodos hoja terminales en `mcts_search` (`legal_actions_fn(state) == []`): al seleccionarse de nuevo, saltan expansión y ejecutan simulación + retropropagación sin crashear.
- Reproducibilidad exacta con dos instancias de `random.Random(seed)` idénticas.
- Árbol con `iterations == 1` o `c == 0.0` (explotación pura tras el barrido inicial).

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_12_mcts_bandits_basics/test_solution.py -v
```
