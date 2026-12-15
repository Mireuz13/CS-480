# Estación 1 — Autopsia de un Bug Silencioso (15 min)

- **Prueba:** `exam_01_python_dsa` (Módulos 0A + 0B)
- **Foco:** Pureza de memoización (`@lru_cache`), *closures* sobre estado mutable, recorridos de grafos y complejidad.

## Contexto de Producción

En un orquestador multi-agente, los agentes pueden delegarse tareas entre sí. Cada transición `(origen, destino, latencia_ms)` tiene una latencia entera **no negativa** (`latency_ms >= 0`), y existen handoffs bidireccionales (por ejemplo, `planner` puede consultar a `verifier` y `verifier` puede devolver control a `planner`).

El módulo siguiente pasó todas las pruebas unitarias escritas con DAGs pequeños y **corre en producción sin lanzar jamás una excepción**. Sin embargo, las métricas de trazas muestran que el router selecciona rutas drásticamente más lentas que el óptimo real cuando hay ciclos entre agentes.

```python
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache


def min_routing_latency_ms(
    transitions: list[tuple[str, str, int]],
    start_agent: str,
    target_agent: str,
) -> int | None:
    """Calcula la latencia mínima (ms) entre dos agentes en un grafo de handoffs."""
    graph: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for src, dst, latency_ms in transitions:
        graph[src].append((dst, latency_ms))

    active_path: set[str] = set()

    @lru_cache(maxsize=None)
    def best_cost_from(node: str) -> int | None:
        if node == target_agent:
            return 0
        if node in active_path:
            return None

        active_path.add(node)
        best: int | None = None
        for nxt, latency_ms in graph.get(node, ()):
            sub_cost = best_cost_from(nxt)
            if sub_cost is not None:
                candidate = latency_ms + sub_cost
                if best is None or candidate < best:
                    best = candidate
        active_path.remove(node)
        return best

    return best_cost_from(start_agent)
```

## Preguntas de Diagnóstico (15 min)

1. **Causa raíz (Python + Estado):** ¿Por qué `min_routing_latency_ms` produce resultados erróneos en silencio sin lanzar ninguna excepción, a pesar de que `active_path.remove(node)` restaura correctamente el conjunto al hacer *backtracking*? Explica qué invariante de `@lru_cache` se rompe aquí.
2. **Contraejemplo mínimo y traza:** Construye el grafo dirigido más pequeño posible (`latency_ms >= 0`) donde la función retorne un costo estrictamente mayor al óptimo real. Traza paso a paso las entradas en `active_path` y en la caché interna de `best_cost_from`, y explica por qué ninguna prueba sobre un DAG reproduce este fallo.
3. **Impacto del "hotfix" ingenuo:** Si un compañero borra `@lru_cache(maxsize=None)` para corregir el resultado, ¿la función pasa a ser exacta? ¿Cuál es su nueva complejidad temporal en el peor caso sobre un grafo denso con ciclos de $V$ agentes y qué riesgo operacional genera en producción?
4. **Corrección estructural (DSA):** ¿Qué algoritmo y qué estructura de datos de la biblioteca estándar deben reemplazar al DFS memoizado para resolver el problema con garantías exactas en grafos con ciclos y pesos no negativos? Indica la complejidad temporal/espacial y escribe el núcleo de la implementación corregida (~12–18 líneas).
