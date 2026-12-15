# Notas de Solución y Rúbrica — Prueba Quincenal 1 (`exam_01_python_dsa`)

> **Uso exclusivo posterior al intento cronometrado:** Revisa estas notas solo después de completar los 45 minutos de las Estaciones 1–3.

---

## Estación 1 — Autopsia Resuelta (`station_1_bug_autopsy.md`)

### 1. Causa raíz (Python + Estado)
- `functools.lru_cache` asume **transparencia referencial** (que `best_cost_from(node)` es una función pura que depende **exclusivamente** de su argumento `node`).
- Sin embargo, `best_cost_from` cierra (*closure*) sobre el conjunto mutable no local `active_path`. Durante una llamada recursiva en un ciclo, `best_cost_from(node)` puede retornar `None` no porque `node` sea incapaz de alcanzar `target_agent`, sino únicamente porque los ancestros presentes en `active_path` bloquean temporalmente la salida.
- Aunque `active_path.remove(node)` restaura el estado al hacer *backtracking*, `@lru_cache` **ya memorizó `None` bajo la clave `node`**, envenenando futuras rutas que alcancen `node` cuando esos ancestros ya no estén en `active_path`. Como todo es Python válido sin índices fuera de rango ni tipos no *hashables*, jamás lanza excepción.

### 2. Contraejemplo mínimo y traza
Grafo dirigido de **4 nodos** y **5 aristas** (todos los pesos $\ge 0$):

```python
transitions = [
    ("router", "planner", 10),
    ("router", "verifier", 1),
    ("planner", "verifier", 1),
    ("planner", "responder", 1),
    ("verifier", "planner", 1),
]
# start_agent = "router", target_agent = "responder"
```

- **Óptimo real:** `"router" -> "verifier" -> "planner" -> "responder"` = `1 + 1 + 1 = 3` ms.
- **Salida real de la función:** `11` ms (`"router" -> "planner" -> "responder"`).

**Traza paso a paso:**
1. `best_cost_from("router")` agrega `"router"` a `active_path = {"router"}` y explora `"planner"` (costo `10`).
2. `best_cost_from("planner")` agrega `"planner"` (`active_path = {"router", "planner"}`) y explora primero `"verifier"`.
3. `best_cost_from("verifier")` agrega `"verifier"` (`active_path = {"router", "planner", "verifier"}`) y llama a `best_cost_from("planner")`. Como la llamada externa a `"planner"` aún no retornó, **no hay entrada en caché todavía**; entra a `best_cost_from("planner")`, detecta `"planner" in active_path`, retorna `None` y **`@lru_cache` guarda `cache["planner"] = None`**.
4. `"verifier"` no tiene más vecinos: quita `"verifier"` de `active_path`, retorna `None` y **`@lru_cache` guarda `cache["verifier"] = None`**.
5. De vuelta en el `"planner"` externo, explora `"responder"` (`0`), obtiene `candidate = 1`, quita `"planner"` de `active_path`, retorna `1` y **sobrescribe `cache["planner"] = 1`**.
6. `"router"` registra `best = 10 + 1 = 11` y explora su segundo vecino `"verifier"`:
   - `best_cost_from("verifier")` hace **CACHE HIT** y retorna el valor envenenado **`None`** inmediatamente sin explorar `verifier -> planner -> responder`!
7. `min_routing_latency_ms` retorna `11` en lugar de `3`.

**Por qué pasan los tests de DAGs:** En un DAG no existen ciclos; por lo tanto `node in active_path` nunca se cumple. La solución óptima desde `node` depende únicamente de `node` (subestructura óptima sin restricciones de ancestros) y `@lru_cache` es válido.

### 3. Riesgo de eliminar `@lru_cache`
- **Exactitud:** Sí, sin `@lru_cache` el DFS explora todos los caminos simples posibles entre `start_agent` y `target_agent`, por lo que encuentra el mínimo exacto (si el grafo no desborda el límite de recursión).
- **Complejidad peor caso:** Explota de polinomial a **super-exponencial $O(V!)$** (enumeración de caminos simples en un grafo denso con ciclos de $V$ nodos).
- **Impacto operacional:** Con apenas ~15–20 agentes densamente conectados, la latencia se dispara de microsegundos a minutos/timeouts y la pila puede lanzar `RecursionError` si $V$ crece.

### 4. Corrección estructural (Algoritmo de Dijkstra con `heapq`)
- **Algoritmo:** **Dijkstra** usando una cola de prioridad min-heap (`heapq`) y un diccionario de mejores distancias `dist` (válido porque `latency_ms >= 0`).
- **Complejidad:** Tiempo $O((V + E) \log V)$ y espacio $O(V + E)$, sin riesgo de `RecursionError`.

```python
import heapq
from collections import defaultdict


def min_routing_latency_ms(
    transitions: list[tuple[str, str, int]],
    start_agent: str,
    target_agent: str,
) -> int | None:
    graph: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for src, dst, latency_ms in transitions:
        if latency_ms < 0:
            raise ValueError("latency_ms must be non-negative")
        graph[src].append((dst, latency_ms))

    dist: dict[str, int] = {start_agent: 0}
    heap: list[tuple[int, str]] = [(0, start_agent)]

    while heap:
        cost, node = heapq.heappop(heap)
        if cost > dist.get(node, float("inf")):
            continue
        if node == target_agent:
            return cost
        for nxt, latency_ms in graph.get(node, ()):
            nxt_cost = cost + latency_ms
            if nxt_cost < dist.get(nxt, float("inf")):
                dist[nxt] = nxt_cost
                heapq.heappush(heap, (nxt_cost, nxt))
    return None
```

### Rúbrica Estación 1 (10 pts)
| Criterio | Puntos |
| :--- | :---: |
| Identifica violación de pureza en `@lru_cache` por *closure* sobre `active_path` | 3 |
| Construye contraejemplo mínimo válido y traza el envenenamiento de `cache[node] = None` | 3 |
| Identifica explosión $O(V!)$ al quitar `@lru_cache` sin cambiar algoritmo | 2 |
| Propone Dijkstra (`heapq`) con complejidad $O((V + E) \log V)$ correcta | 2 |

---

## Estación 2 — Matriz de Evaluación y Cálculos (`station_2_tradeoffs.md`)

### Cálculos de Referencia (Back-of-the-Envelope)
1. **RAM de 100,000 entradas acotadas:**
   - Payload (~1.5 KB) + digest SHA-256 (32–64 B) + metadatos/punteros con `__slots__` (~200–350 B) $\approx$ **1.8–2.0 KB/entrada**.
   - $100{,}000 \times 2\text{ KB} \approx \mathbf{200\text{ MB}}$, cabe holgadamente en el límite de **512 MB** (dejando ~300 MB para el intérprete, sockets y buffers `asyncio`).
   - **Sin tope `maxsize` (Diseño C):** una ráfaga de **4,000 req/s** de claves únicas con TTL = 600 s acumula $4{,}000 \times 600 = 2{,}400{,}000$ entradas $\approx \mathbf{4.3\text{ GB}}$ $\rightarrow$ **OOM inmediato**.
2. **CPU, GIL y *Event Loop*:**
   - `hashlib.sha256` sobre 4 KB ejecuta en C y **libera el GIL** (~3–5 µs). Normalización simple de string (~10–25 µs). A 2,000–4,000 req/s consume ~5–15% de 1 vCPU (< 0.1 ms por request).
   - `ProcessPoolExecutor` a 2,000–4,000 req/s paga serialización `pickle` de 4 KB + IPC por pipe + cambio de contexto en **cada** petición, agregando cientos de µs a varios ms bajo contención de cola en 2 workers $\rightarrow$ **rompe p99 < 5 ms**.
   - Un *sweep* síncrono de 100,000 entradas en Python puro tarda ~15–40 ms continuos dentro del *event loop* cada 10 s. A 2,000 req/s congela ~30–80 peticiones concurrentes en cada pausa, disparando la cola **p99** por encima de 5 ms.

### Matriz Comparativa de los 3 Diseños

| Diseño | Qué se gana | Qué se sacrifica / rompe | Veredicto frente a SLAs |
| :--- | :--- | :--- | :--- |
| **A (`OrderedDict` + *sweep* 100k cada 10 s)** | Máxima simplicidad; operaciones LRU implementadas en C (`OrderedDict`); RAM acotada (~200–220 MB con `slots=True`); cero overhead IPC. | El *sweep* bloqueante de 100k claves cada 10 s congela el *event loop* ~15–40 ms, violando **p99 < 5 ms**; además, sin índice por TTL, claves frías expiradas sobreviven hasta el siguiente *sweep*. | **Rechazado tal cual** (viola p99). **Viable si** se reemplaza el *sweep* total por purga incremental acotada o `heapq` auxiliar. |
| **B (`dict`+DLL `__slots__` + `heapq` *tombstones* + purga $K=32$)** | Latencia predecible sin pausas *stop-the-world* (lookup $O(1)$ + máx. 32 *pops* $O(\log N)$ $\ll$ 1 ms); RAM acotada por `maxsize` + `__slots__` + compactación del heap; TTL variable exacto sin IPC. | Mayor complejidad de código y mantenimiento (punteros `prev`/`next` en Python puro son más lentos que C `OrderedDict` y propensos a errores); exige compactar *tombstones* y vigilar que la normalización no crezca a trabajo CPU pesado. | **Recomendado** (único diseño que cumple **512 MB**, **p99 < 5 ms** y **4,000 req/s** simultáneamente). |
| **C (`dict` + `heapq` sin LRU + `ProcessPoolExecutor`)** | Aísla hipotético trabajo CPU-bound del GIL; expiración exacta de TTL variable en $O(\log N)$ sin punteros DLL manuales. | **Doble fallo fatal:** (1) Sin `maxsize`/LRU explota a >4 GB en ráfagas (OOM > 512 MB); (2) `pickle` + IPC a 2,000–4,000 req/s satura 2 vCPUs y destruye p99 < 5 ms para un SHA-256 que en C ya dura ~4 µs. | **Descartado** (falla tanto en RAM como en latencia y throughput). |

### Nota de Arquitectura (Síntesis Bonus)
Una variante híbrida igual de sólida en producción combina **`OrderedDict`** (aprovechando LRU en C) + **`heapq` de *tombstones* con purga acotada $K=32$** (evitando punteros DLL manuales y el *sweep* bloqueante de 100k claves), manteniendo el hash en C sin `ProcessPoolExecutor`.

### Rúbrica Estación 2 (10 pts)
| Criterio | Puntos |
| :--- | :---: |
| Análisis cuantitativo de RAM (calcula ~200 MB vs explosión OOM en Diseño C sin `maxsize`) | 3 |
| Identifica el bloqueo del *event loop* por el *sweep* de 100k en Diseño A sobre el p99 | 2.5 |
| Descarta `ProcessPoolExecutor` en Diseño C por overhead de `pickle`/IPC frente a `hashlib` en C | 2.5 |
| Evalúa trade-off de mantenimiento/compactación de *tombstones* en Diseño B y da veredicto claro | 2 |
