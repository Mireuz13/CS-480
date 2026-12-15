# Módulo 0B: Algoritmos y Estructuras de Datos para Programación y Agentes (`week_00b_algorithms_dsa`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`alg_01_hashmaps_and_lru_cache`](./alg_01_hashmaps_and_lru_cache/) | `alg_01_hashmaps_and_lru_cache` | `implement` | `stdlib` | `warmup` | Implementar un **LRU Cache** $O(1)$ desde cero (tabla hash + lista doblemente enlazada) para entender memoización y caché semántico. |
| [`alg_02_sliding_window_and_two_pointers`](./alg_02_sliding_window_and_two_pointers/) | `alg_02_sliding_window_and_two_pointers` | `implement` | `stdlib` | `warmup` | Ventana deslizante (*Sliding Window*) y dos punteros aplicados a *chunking* con solapamiento y control de presupuestos de tokens en flujos continuos. |
| [`alg_03_heaps_and_top_k`](./alg_03_heaps_and_top_k/) | `alg_03_heaps_and_top_k` | `implement` | `stdlib` | `warmup` | Usar colas de prioridad (`heapq`) para mantener el **Top-K** de documentos más relevantes en un stream de $N$ elementos en $O(N \log K)$ sin ordenar todo. |
| [`alg_04_trie_and_inverted_index`](./alg_04_trie_and_inverted_index/) | `alg_04_trie_and_inverted_index` | `implement` | `stdlib` | `warmup` | Construir un **Trie** (autocompletado/prefijos) y un **Índice Invertido** con intersección de *posting lists* (base de BM25 y búsqueda híbrida). |
| [`alg_05_bfs_dfs_and_cycle_detection`](./alg_05_bfs_dfs_and_cycle_detection/) | `alg_05_bfs_dfs_and_cycle_detection` | `implement` | `stdlib` | `warmup` | Recorridos **BFS** (camino más corto) y **DFS** con detección de ciclos en grafos dirigidos (base para detectar bucles infinitos en agentes y grafos de estado). |
| [`alg_06_dag_topological_sort`](./alg_06_dag_topological_sort/) | `alg_06_dag_topological_sort` | `implement` | `stdlib` | `warmup` | Ordenamiento topológico (algoritmo de Kahn) sobre un **DAG** para planificar y ejecutar subtareas dependientes en paralelo (*fan-out / fan-in*). |
| [`alg_07_dijkstra_and_astar`](./alg_07_dijkstra_and_astar/) | `alg_07_dijkstra_and_astar` | `implement` | `stdlib` | `warmup` | Búsqueda de costo mínimo (**Dijkstra / A\***) aplicada a enrutamiento de modelos/herramientas bajo restricciones de costo y latencia. |
| [`alg_08_backtracking_and_beam_search`](./alg_08_backtracking_and_beam_search/) | `alg_08_backtracking_and_beam_search` | `implement` | `stdlib` | `warmup` | **Backtracking** y **Beam Search** (exploración de los $k$ mejores caminos parciales) aplicados a planificación multi-paso y *Tree of Thoughts*. |
| [`alg_09_dynamic_programming_knapsack`](./alg_09_dynamic_programming_knapsack/) | `alg_09_dynamic_programming_knapsack` | `implement` | `stdlib` | `warmup` | **Programación Dinámica** (problema de la mochila 0/1) aplicado a *Context Packing*: elegir el subconjunto de documentos de mayor relevancia que quepa dentro de un presupuesto estricto de tokens. |
| [`alg_10_lcs_and_fuzzy_diff`](./alg_10_lcs_and_fuzzy_diff/) | `alg_10_lcs_and_fuzzy_diff` | `implement` | `stdlib` | `warmup` | Subsecuencia Común Más Larga (**LCS** / distancia de Levenshtein) para aplicar parches de código tolerantes a pequeños cambios (*drift*) sin corromper archivos. |
| [`alg_11_token_bucket_rate_limiter`](./alg_11_token_bucket_rate_limiter/) | `alg_11_token_bucket_rate_limiter` | `implement` | `stdlib` | `warmup` | Algoritmo **Token Bucket** y *Sliding Window Log* para limitar peticiones por minuto (RPM) y tokens por minuto (TPM) sin violar cuotas de API. |
| [`alg_12_mcts_bandits_basics`](./alg_12_mcts_bandits_basics/) | `alg_12_mcts_bandits_basics` | `implement` | `stdlib` | `warmup` | Fundamentos de exploración vs. explotación (**Multi-Armed Bandits / UCB1** y esqueleto de **MCTS**) como puente conceptual hacia la toma de decisiones de agentes y *Reinforcement Learning* (Unidad VII). |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_00b_algorithms_dsa -m 'not live'
```
