# Configuración Lista para OpenMAIC — Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica con trazas en pizarra cómo lograr O(1) en LRU Cache sin OrderedDict (dict + lista doblemente enlazada con centinelas head/tail), O(N) en Sliding Window + Two Pointers para chunking con solapamiento y control de tokens, y O(N log K) con RAM O(K) usando heapq como Min-Heap acotado.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 cuestiona al profesor proponiendo usar OrderedDict en vez de nodos prev/next manuales y un Max-Heap con -score en vez de un Min-Heap de tamaño K, forzando la demostración de memoria O(K) vs O(N) y de los nodos centinela.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción a las 3 AM (evicción O(N) en listas, chunking roto o O(N*W), sorted() OOM en streams).
- Escena 2 (6 min): Diagrama Mermaid y analogía de las 3 herramientas (directorio + fichas imantadas, dos marcadores en cinta, portero del podio VIP de tamaño K).
- Escena 3 (6 min): Traza paso a paso en pizarra (centinelas head/tail, while curr_tokens > max_tokens, heapreplace) y refutación a Sofía.
- Escena 4 (4 min): Los 3 casos borde silenciosos (put sobre clave existente + del map[key], overlap >= window_size, TypeError en empates de tuplas con dict en heapq).
- Escena 5 (2 min): Quiz relámpago de predicción combinando LRU + Min-Heap y puente inmediato a week_00b_algorithms_dsa/alg_01_hashmaps_and_lru_cache/starter.py .. alg_03_heaps_and_top_k/starter.py.
```
