# Configuración Lista para OpenMAIC — Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica planificación paralela por oleadas con el algoritmo de Kahn en DAGs, enrutamiento de menor costo con Dijkstra y A* usando heurística admisible (h(n) <= h*(n)), y búsqueda acotada en Tree of Thoughts combinando Backtracking con Beam Search de ancho k.
2. Compañero Estudiante Escéptico ("Sofía"): En el minuto 10 propone inflar la heurística de A* (h(n) = 3 * h*) para ir más rápido y terminar apenas se ve el nodo Goal al hacer heappush, forzando la refutación en pizarra con un contraejemplo numérico exacto.

Estructura estricta:
- Escena 1 (2 min): Fallos en producción (ejecución serial en lugar de oleadas, ruta subóptima por heurística inadmisible, explosión exponencial 5^8 en Tree of Thoughts).
- Escena 2 (6 min): Diagrama Mermaid y analogías (cocina por oleadas, GPS con brújula que no miente, expedición acotada por ancho k).
- Escena 3 (6 min): Traza paso a paso de Kahn con snapshot de nivel, relajación A* con lazy deletion, Beam Search nivel a nivel y debate con Sofía.
- Escena 4 (4 min): Los 3 casos borde silenciosos (ciclo parcial con nodos raíz válidos en Kahn, marcar visited al empujar vs relajar aristas en Dijkstra/A*, ramas inválidas y beam vacío en Beam Search).
- Escena 5 (2 min): Quiz relámpago numérico de A* inadmisible + oleadas de Kahn y puente a week_00b_algorithms_dsa/alg_06_dag_topological_sort/starter.py .. alg_08_backtracking_and_beam_search/starter.py.
```
