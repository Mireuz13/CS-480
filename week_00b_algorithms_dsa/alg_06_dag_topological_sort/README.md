# `alg_06` — Ordenamiento Topológico y Ejecución Paralela en DAGs (`alg_06_dag_topological_sort`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar el **algoritmo de Kahn** determinista (`topological_sort_kahn`) y un planificador por niveles (`parallel_execution_waves`) para ejecutar subtareas de un DAG en oleadas paralelas (*fan-out / fan-in*), rechazando dependencias cíclicas con `ValueError`.

## ¿Qué se rompe en producción sin esto?
Un orquestador multi-agente sin ordenamiento topológico ejecuta herramientas secuencialmente cuando podrían correr en paralelo (multiplicando la latencia total) o se queda colgado esperando un *deadlock* circular (`A` espera a `B` y `B` espera a `A`) sin fallar temprano.

```text
  dependencies (task -> prerequisites):
    "fetch_docs": []         "fetch_user": []
          │                        │
          ├──────────┬─────────────┘
          ▼          ▼
      "rerank"   "summarize"           ──▶  Wave 0: ["fetch_docs", "fetch_user"]
          │          │                      Wave 1: ["rerank", "summarize"]
          └────┬─────┘                      Wave 2: ["final_reply"]
               ▼
         "final_reply"
```

## Contrato de Funciones (`starter.py`)

Presta atención a la dirección de las aristas en cada función:

1. `topological_sort_kahn(graph: Mapping[str, Sequence[str]]) -> list[str]`
   - `graph[u]` contiene las aristas salientes `u -> v` (`u` debe ejecutarse **antes** que cada `v`).
   - Incluye automáticamente nodos que solo aparezcan como destino en `graph.values()`.
   - Usa el algoritmo de Kahn con *min-heap* (`heapq`) sobre los nodos con `in_degree == 0` para garantizar un ordenamiento determinista (desempate lexicográfico).
   - Si existe algún ciclo (no se procesan todos los nodos), lanza `ValueError`.

2. `parallel_execution_waves(dependencies: Mapping[str, Sequence[str]]) -> list[list[str]]`
   - `dependencies[task]` contiene los **prerrequisitos** que deben completarse **antes** de ejecutar `task` (ej. `{"rerank": ["fetch_docs"]}`).
   - Agrupa las subtareas mediante Kahn por niveles (BFS por capas): cada oleada lista todas las subtareas cuyos prerrequisitos ya finalizaron en oleadas anteriores, **ordenadas lexicográficamente**.
   - Si `dependencies` está vacío, retorna `[]`.
   - Si existe cualquier ciclo (incluyendo auto-dependencias o ciclos en componentes parciales), lanza `ValueError`.

## Casos Borde que tu Código Debe Resistir
- Grafo vacío `{}` -> `topological_sort_kahn({}) == []` y `parallel_execution_waves({}) == []`.
- Tareas/nodos mencionados solo como vecinos o prerrequisitos sin clave propia en el diccionario de entrada.
- Prerrequisitos o aristas repetidas (ej. `{"b": ["a", "a"]}` no debe duplicar el `in_degree` de `"b"` en `parallel_execution_waves`).
- Ciclo parcial conectado a un prefijo acíclico (`A -> B -> C -> B`) o auto-lazo (`A -> A`) -> ambas funciones deben lanzar `ValueError`.
- Múltiples tareas listas al mismo tiempo -> desempate lexicográfico estricto para reproducibilidad en tests.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_06_dag_topological_sort/test_solution.py -v
```
