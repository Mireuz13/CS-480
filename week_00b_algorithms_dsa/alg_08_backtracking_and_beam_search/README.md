# `alg_08` — Backtracking con Poda y Beam Search (`alg_08_backtracking_and_beam_search`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar `solve_constrained_plan` (backtracking con poda temprana sobre planes multi-etapa) y `beam_search` (exploración paralela de los $k$ mejores caminos parciales para *Tree of Thoughts*).

## ¿Qué se rompe en producción sin esto?
Explorar por fuerza bruta todas las combinaciones de herramientas en un plan de $N$ pasos explota exponencialmente ($b^N$), y seguir un único camino codicioso (*greedy*) queda atrapado en óptimos locales donde el primer paso parecía bueno pero el paso 3 falla la verificación.

```text
  Backtracking con poda:                  Beam Search (beam_width = 2):
    Etapa 0: [plan_a ($8), plan_b ($2)]     t=0:  [root]
               │ (poda si costo+min>max)    t=1:  top-2: [t1_a (0.9), t1_b (0.8)]  (descarta t1_c 0.2)
               ▼                            t=2:  expande solo top-2 ──▶ top-2 soluciones goal
    Etapa 1: verifica conflictos y deps
```

## Contrato de Clases y Funciones (`starter.py`)

1. Dataclasses auxiliares ya provistas en `starter.py`:
   - `PlanStep(name: str, cost: float, tags: tuple[str, ...] = ())`
   - `PlanConstraints(required_tags=(), forbidden_pairs=(), dependencies={}, prefix_predicate=None)`

2. `solve_constrained_plan(steps: Sequence[Sequence[PlanStep]], max_budget: float, constraints: PlanConstraints | None = None) -> list[PlanStep] | None`
   - Selecciona exactamente una opción `PlanStep` por cada etapa en `steps` respetando `sum(cost) <= max_budget`, `forbidden_pairs`, `dependencies` (nombres de pasos previos ya elegidos), `required_tags` y `prefix_predicate(prefix)`.
   - Debe realizar **poda temprana** en cada nivel: cota inferior de presupuesto (`current_cost + opt.cost + suffix_min_cost[idx + 1] > max_budget`), pares prohibidos, dependencias insatisfechas, `required_tags` inalcanzables en el sufijo restante y `prefix_predicate`.
   - Lanza `ValueError` si `max_budget < 0` o alguna opción tiene `cost < 0` (o no finito). Retorna `None` si no hay plan válido (incluyendo si alguna etapa está vacía).

3. `beam_search(initial_state: S, expand_fn: Callable[[S], Iterable[S]], score_fn: Callable[[S], float], beam_width: int, max_depth: int, is_goal: Callable[[S], bool]) -> list[tuple[float, list[S]]]`
   - Expande nivel a nivel hasta `max_depth`, manteniendo en cada profundidad solo los `beam_width` mejores estados activos según `score_fn(state)` (mayor puntaje primero, desempate determinista por orden de generación).
   - Los caminos que alcanzan `is_goal(state) == True` se registran como soluciones completadas y no se expanden más allá del objetivo.
   - Retorna hasta `beam_width` tuplas `(score, path)` correspondientes a soluciones goal encontradas, ordenadas de mayor a menor `score`. Lanza `ValueError` si `beam_width <= 0` o `max_depth < 0`.

## Casos Borde que tu Código Debe Resistir
- Espacio combinatorio grande ($3^{12}$ combinaciones) donde una restricción en los primeros pasos o cota de presupuesto debe podar en milisegundos sin evaluar todo el árbol.
- Planes con `steps = []` (etapa cero -> `[]` si `required_tags` está vacío y el predicado acepta `()`) o una etapa sin opciones (`[[]]` -> `None`).
- En `beam_search`, `is_goal(initial_state)` ya verdadero, ramas muertas (`expand_fn` devuelve `[]`), estados no comparables (`dict`) y caminos que pierden ventaja al inicio pero recuperan puntaje antes de `max_depth`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_08_backtracking_and_beam_search/test_solution.py -v
```
