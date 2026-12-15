# Configuración Lista para OpenMAIC — Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica Trie + Índice Invertido con intersección ordenada de dos punteros O(|A|+|B|) como base de BM25, BFS con deque para rutas mínimas sin pesos y DFS de 3 colores (WHITE/GRAY/BLACK) para detectar ciclos reales sin falsos positivos en grafos dirigidos de agentes.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 desafía al profesor proponiendo usar un simple `visited = set()` binario para detectar ciclos en DFS y `set(A) & set(B)` para intersecar posting lists, forzando la demostración en pizarra con un diamante DAG y costos de memoria/orden en posting lists.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (escaneo lineal O(N*L), rodeos en DFS y falso ciclo en diamante o bucle infinito en agentes).
- Escena 2 (6 min): Diagrama Mermaid y analogía del índice técnico (Trie + posting lists) y el hilo de Ariadna con pintura fresca (WHITE/GRAY/BLACK).
- Escena 3 (6 min): Traza paso a paso de intersección two-pointer, traza diamante vs ciclo en DFS 3 colores y refutación directa a Mateo.
- Escena 4 (4 min): Los 3 casos borde silenciosos (is_end en Trie, duplicados/listas vacías en posting lists, marcar visited al encolar en BFS + componentes desconectados/auto-bucles en DFS).
- Escena 5 (2 min): Quiz relámpago sobre diamante + ciclo desconectado + Trie y puente a week_00b_algorithms_dsa/alg_04_trie_and_inverted_index/starter.py y alg_05_bfs_dfs_and_cycle_detection/starter.py.
```
