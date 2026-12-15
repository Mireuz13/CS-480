# Cápsula OpenMAIC (20 min): LRU Cache O(1), Ventana Deslizante y Top-K en Streams

- **Curso:** CS-480 · **Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un runtime agéntico de baja latencia no re-escanea ni ordena todo en cada turno: evicta caché semántico en `O(1)` (`dict` + lista doblemente enlazada), parte documentos con solapamiento en `O(N)` (Sliding Window / Two Pointers) y mantiene los `K` mejores chunks de un stream infinito en `O(N log K)` con `O(K)` de RAM (`heapq`).*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00b_algorithms_dsa/alg_01_hashmaps_and_lru_cache/starter.py`, `alg_02_sliding_window_and_two_pointers/starter.py` y `alg_03_heaps_and_top_k/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prototipo (50 prompts, 1 PDF pequeño):
  cache.remove(key); cache.append(key)     ──► 0.02 ms ✅
  sorted(all_docs, reverse=True)[:5]       ──► 1 ms ✅

En producción (100k embeddings en caché + stream de 5M chunks):
  1) list.pop(0) / list.remove() en LRU    ──► 💥 O(N) por lookup -> p99 salta de 0.1 ms a 18 ms
  2) Chunking sin solapamiento o O(N*W)    ──► 💥 Corta código a la mitad o re-tokeniza cada ventana
  3) sorted(stream)[:k] sobre 5M docs      ──► 💥 OOM Kill (RAM O(N)) + O(N log N) antes de responder
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **3 tuberías atascadas en rojo** (`O(N) list eviction`, `O(N*W) rescan`, `O(N log N) full sort`) y al lado su **reemplazo verde**: `dict + DLL O(1)`, `Two Pointers O(N)` y `Min-Heap tamaño K en O(N log K)`.
- Escribir arriba en grande: **"Nunca pagues O(N) cuando el contrato es O(1) u O(log K)"**.

### Guion de Voz (Profesor IA)
> "En sistemas agénticos, los algoritmos clásicos no son relleno de entrevistas: deciden si tu pipeline RAG responde en 40 milisegundos o muere por OOM a las 3 de la mañana. Si gestionas tu caché semántico con listas de Python, cada consulta cuesta `O(N)`. Si troceas documentos sin ventana deslizante continua, mutilas funciones enteras o re-cuentas tokens en `O(N^2)`. Y si ordenas millones de fragmentos para quedarte solo con 5, colapsas la RAM. Hoy resolvemos las tres piezas en complejidad óptima."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Tres Estructuras en Cadena

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    Q["Query / Prompt"] --> LRU["1. LRU Cache O(1) (dict + Lista Doble)"]
    LRU -->|"Miss -> Ingesta"| SW["2. Sliding Window + Two Pointers O(N)"]
    SW -->|"Stream N chunks"| HK["3. Min-Heap tamaño K (heapq) O(N log K)"]
    HK --> TOP["Top-K Contexto en RAM O(K)"]
```

### Analogía Clave
- **Estación de triaje en 3 pasos:**
  1. **LRU Cache sin `OrderedDict` (`dict` + Lista Doblemente Enlazada con centinelas `head`/`tail`):** Un directorio telefónico (`dict[key -> Node]`) conectado a una fila de fichas imantadas por ambos lados (`prev` y `next`). El mapa localiza cualquier ficha en `O(1)`; los 4 punteros la despegan y la mueven al frente (*MRU*) o expulsan la última (*LRU*, `tail.prev`) sin desplazar ni un solo vecino.
  2. **Sliding Window & Two Pointers (`left`, `right`):** Dos marcadores deslizándose en la misma dirección sobre una cinta de tokens. `right` avanza acumulando tokens hasta el tope; cuando emites el chunk o excedes presupuesto, `left` avanza dejando un puente de `overlap` tokens. Cada token entra y sale a lo sumo una vez: tiempo lineal `O(N)`.
  3. **Min-Heap de tamaño `K` (`heapq`):** Un podio VIP invertido de exactamente `K` sillas donde el **peor** del Top-K (`heap[0]`) hace de portero. Todo candidato con score menor rebota en `O(1)`; si supera al portero, lo sustituye con `heapreplace` en `O(log K)`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) LRU Cache (cap=2) con centinelas H <-> T (sin if node is None!):
   put(A, 1)  ──► H <-> [A:1] <-> T
   put(B, 2)  ──► H <-> [B:2] <-> [A:1] <-> T          (MRU junto a H)
   get(A)     ──► dict[A] O(1) -> mover tras H:  H <-> [A:1] <-> [B:2] <-> T
   put(C, 3)  ──► lleno! Evicta tail.prev [B], DEL map["B"], inserta [C] tras H

2) Sliding Window (size=100, overlap=20 -> step=80) + Budget Window:
   while curr_tokens > max_tokens:                     # Dos punteros monótonos
       curr_tokens -= token_cost[left]; left += 1

3) Min-Heap (K=2) sobre stream [0.40, 0.90, 0.20, 0.85]:
   [0.40] -> [0.40, 0.90] -> 0.20 < 0.40 (ignora!) -> 0.85 > 0.40: heapreplace -> [0.85, 0.90]
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué cablear nodos `prev` y `next` a mano si Python ya trae `OrderedDict`? ¡Y para el Top-K con `heapq`, si busco los scores **más altos**, no debería usar un Max-Heap negando los scores (`-score`)?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué implementar la lista doble:** `OrderedDict` oculta exactamente esa estructura (`dict` + DLL). Construirla con nodos centinela `head`/`tail` te enseña el patrón exacto que luego usarás al añadir **expiración TTL** o **evicción por peso en bytes/tokens**, y elimina ramas `if head is None` propensas a bugs.
  2. **Por qué Min-Heap de tamaño `K` vence al Max-Heap de tamaño `N`:** Traza `N = 5,000,000` y `K = 5`. Un Max-Heap con `-score` tiene que guardar los **5 millones** de elementos en memoria (`O(N)` RAM) y pagar `O(log N)` por inserción. Un **Min-Heap acotado a `K`** solo ocupa `5` espacios en RAM (`O(K)`) porque `heap[0]` actúa como cota inferior: todo elemento menor al peor de los 5 mejores se descarta al instante.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `put` sobre clave existente o fuga en `dict` al evictar** | `cache = LRUCache(2); put("a", 1); put("b", 2); put("a", 99); put("c", 3)` | `put("a", 99)` actualiza in-place y promueve `"a"` a MRU sin evictar `"b"` (expulsa `"b"` cuando entra `"c"`, no `"a"`). Al evictar, **debes hacer `del map[lru.key]`** además de desenlazar el nodo, o el `dict` fuga memoria y devuelve hits fantasma. |
| **2. `overlap >= window_size` o elemento mayor al presupuesto** | `chunk_tokens(tokens, window=128, overlap=128)` o un único mensaje de 900 tokens con `budget=500` | Si `step = window - overlap <= 0`, el puntero `left` no avanza y entras en **bucle infinito** (debe validarse `0 <= overlap < window`). En ventana dinámica con dos punteros, si un único ítem supera `budget`, valida `left <= right` para no dejar `curr_tokens < 0` ni invertir los punteros. |
| **3. Empates en `heapq` con diccionarios o dataclasses** | `heapq.heappush(h, (0.95, {"doc": "a"}))` seguido de `(0.95, {"doc": "b"})` | Al empatar `score == 0.95`, Python intenta comparar `dict < dict` y lanza **`TypeError: '<' not supported`**. Usa un desempate comparable `(score, tie_id, payload)` donde `tie_id` rompa empates de forma determinista (por ejemplo `-idx` o `doc_id`). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Ejecutas esta secuencia en un `LRUCache(capacity=2)` y luego filtras un stream con `Min-Heap(K=2)`:

```python
cache = LRUCache(2)
cache.put("p1", "resp1")
cache.put("p2", "resp2")
_ = cache.get("p1")        # hit!
cache.put("p2", "resp2_v2")
cache.put("p3", "resp3")   # ¿quién sale?

# Stream Top-2 scores: [0.30, 0.80, 0.50, 0.95, 0.40]
```

¿Qué clave queda **expulsada** del `LRUCache` tras `put("p3", ...)` y qué contiene `heap[0]` al final del stream?

- **A)** Sale `"p2"` (por haberse insertado primero como valor v1) y `heap[0] == 0.95`
- **B)** Sale `"p1"` (porque `put("p2", "resp2_v2")` promovió `"p2"` a MRU) y `heap[0] == 0.80`
- **C)** Sale `"p1"` y `heap[0] == 0.95`
- **D)** Sale `"p3"` porque la caché ya estaba llena y `heap[0] == 0.50`

*(Respuesta correcta: **B**. Abre ahora `week_00b_algorithms_dsa/alg_01_hashmaps_and_lru_cache/starter.py`, y continúa con `alg_02_sliding_window_and_two_pointers/starter.py` y `alg_03_heaps_and_top_k/starter.py`).*
