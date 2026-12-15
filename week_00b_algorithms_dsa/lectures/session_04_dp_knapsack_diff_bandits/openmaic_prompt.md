# Configuración Lista para OpenMAIC — Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 4

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica Context Packing óptimo con Programación Dinámica Mochila 0/1 vs greedy por ratio, Fuzzy Diff tolerante a drift con LCS y distancia de Levenshtein, Rate Limiting con Token Bucket (lazy refill) vs Sliding Window Log para RPM/TPM, y exploración vs explotación con Multi-Armed Bandits (UCB1) y las 4 fases de MCTS.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 desafía al profesor afirmando que ordenar por score/tokens basta para Context Packing y que un Token Bucket requiere un hilo en segundo plano recargando tokens periódicamente, forzando la refutación en pizarra con contraejemplo numérico y fórmula O(1) de lazy refill.

Estructura estricta:
- Escena 1 (2 min): Los 4 fallos en producción (greedy dejando huecos de tokens, str.replace roto ante drift, ráfagas 2x en frontera de minuto y router 100% greedy que abandona modelos sanos).
- Escena 2 (6 min): Diagrama Mermaid y analogías (maleta indivisible, alineamiento de ADN, tinaco con goteo vs libro de visitas, catador curioso en UCB1/MCTS).
- Escena 3 (6 min): Traza paso a paso de la tabla DP 0/1 (bucle en reversa), cálculo lazy refill con time.monotonic(), prioridad n_i == 0 en UCB1 y debate con Mateo.
- Escena 4 (4 min): Los 3 casos borde silenciosos (bucle creciente en DP 1D que duplica documentos, matches ambiguos en Fuzzy Diff / reloj no monotónico, y ZeroDivisionError con n_i == 0 en UCB1/MCTS).
- Escena 5 (2 min): Quiz relámpago numérico combinando Knapsack 0/1 + Token Bucket y puente directo a week_00b_algorithms_dsa/alg_09_dynamic_programming_knapsack/starter.py .. alg_12_mcts_bandits_basics/starter.py.
```
