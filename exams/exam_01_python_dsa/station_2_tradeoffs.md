# Estación 2 — Decisión de Arquitectura / Trade-offs (15 min)

- **Prueba:** `exam_01_python_dsa` (Módulos 0A + 0B)
- **Foco:** Estructuras de datos en memoria (LRU + TTL), huella de RAM en Python, modelo de concurrencia (`asyncio` / GIL / `ProcessPoolExecutor`) y latencia de cola (`p99`).

## Escenario de Producción

Estás diseñando un *gateway* de inferencia en **Python 3.11** (1 proceso `uvicorn` con `asyncio`, dentro de un contenedor limitado a **512 MB de RAM** y **2 vCPUs**). El servicio procesa **2,000 req/s sostenidas** (con ráfagas de **4,000 req/s**) y limita a **64 llamadas concurrentes** las peticiones enviadas al LLM upstream.

Antes de llamar al upstream, cada petición entrante (~**4 KB** de prompt) normaliza espacios en blanco, calcula un hash SHA-256 (`hashlib.sha256`) y consulta una caché en memoria de hasta **100,000 entradas** (~**1.5 KB** por respuesta cacheada) con política híbrida **LRU + TTL variable** (el TTL oscila entre **30 s** y **600 s** según el tier del cliente, y las entradas expiradas deben liberar RAM oportunamente). El SLA exige **p99 < 5 ms** para todo el pipeline local (normalización + hash + lookup/evicción de caché) y **cero OOM** ante ráfagas de claves únicas.

## Alternativas de Diseño a Evaluar

- **Diseño A (`OrderedDict` + *sweep* periódico en `asyncio`):** Usar `collections.OrderedDict` para LRU en $O(1)$ guardando nodos `@dataclass(slots=True)` con `(response, expires_at)`, `asyncio.Semaphore(64)` para el upstream, normalización/SHA-256 síncronos en la corrutina, expiración perezosa al leer y un *sweep* síncrono que escanea las 100,000 claves cada 10 s dentro del *event loop*.
- **Diseño B (`dict` + DLL `__slots__` + `heapq` con *tombstones* en `asyncio`):** Usar `dict` + Lista Doblemente Enlazada manual con `__slots__` para LRU en $O(1)$, acoplada a un min-heap `heapq` de `(expires_at, version, key)` que purga como máximo $K = 32$ entradas expiradas por petición (compactando el heap si `len(heap) > 2 * maxsize`), junto con `asyncio.Semaphore(64)` y normalización/SHA-256 en la corrutina.
- **Diseño C (`dict` + `heapq` por TTL sin LRU + `ProcessPoolExecutor`):** Delegar normalización y SHA-256 de cada payload de 4 KB a un `ProcessPoolExecutor(max_workers=2)` para evitar el GIL, usar únicamente un `dict` + `heapq` por `expires_at` (sin evicción LRU ni tope duro `maxsize`), y proteger el upstream con `asyncio.Semaphore(64)`.

## Consigna (15 min)

Para **cada** diseño (**A**, **B** y **C**), responde en **3 bullets concisos** (apoyándote en estimaciones numéricas de RAM, latencia y complejidad):

1. **Qué se gana:** Ventaja concreta en complejidad $O(\cdot)$, memoria, simplicidad o modelo de ejecución.
2. **Qué se sacrifica o rompe:** Costo oculto o fallo bajo **2,000–4,000 req/s**, **512 MB RAM** o **p99 < 5 ms**.
3. **Veredicto:** Si cumple o viola el SLA y qué ajuste mínimo (si aplica) lo haría viable.

Cierra con **2 líneas** recomendando la arquitectura final para producción y justificando el criterio decisivo.
