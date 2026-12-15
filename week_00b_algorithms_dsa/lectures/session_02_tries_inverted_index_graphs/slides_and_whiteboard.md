# Cápsula OpenMAIC (20 min): Índices Invertidos, BFS/DFS y Detección de Ciclos en Agentes

- **Curso:** CS-480 · **Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Antes de pagar embeddings o llamar herramientas, un Trie (`O(P)`) + Índice Invertido con intersección de dos punteros (`O(|A| + |B|)`) recuperan candidatos al instante, mientras BFS (`deque`) encuentra la ruta mínima de saltos y DFS de 3 colores (`WHITE/GRAY/BLACK`) distingue ciclos infinitos reales de diamantes válidos en grafos de agentes.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00b_algorithms_dsa/alg_04_trie_and_inverted_index/starter.py` y `alg_05_bfs_dfs_and_cycle_detection/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prototipo (10 documentos, 3 herramientas lineales):
  [d for d in docs if "rag" in d and "mcp" in d]  ──► 1 ms ✅
  visited = set() para detectar bucles del agente ──► parece funcionar ✅

En producción (500k documentos + grafo dirigido de sub-agentes):
  1) Escaneo lineal sin índice invertido  ──► 💥 O(N * L) por consulta -> segundos antes del LLM
  2) Usar DFS para enrutar herramientas    ──► 💥 Toma cadena de 8 saltos existiendo una de 2
  3) visited = set() binario en grafo DAG  ──► 💥 Diamante A->B->D y A->C->D da FALSO ciclo
                                                 (o bucle Planner<->Reviewer quema 50 USD!)
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dividir la pizarra en dos columnas: **Izquierda (Búsqueda Léxica):** tachar un `for doc in all_docs` y dibujar `Trie -> Posting Lists ordenadas -> Intersección O(|A|+|B|)`.
- **Derecha (Grafos de Agentes):** dibujar al lado un **Diamante válido (`A -> {B,C} -> D`)** y un **Bucle mortal (`B -> C -> B`)**, marcando en color **Gris** el nodo activo en pila.

### Guion de Voz (Profesor IA)
> "Un sistema agéntico vive entre dos grafos y un índice: por un lado busca comandos y documentos en milisegundos sin escanear todo el disco; por otro navega estados y herramientas sin quedarse atrapado en bucles infinitos. Si usas fuerza bruta sobre textos, tu latencia se dispara; y si confundes un grafo con rutas convergentes con un ciclo infinito, o bien abortas planes válidos o dejas que dos agentes se reenvíen la tarea hasta agotar tu saldo."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Índice Invertido y Brújula de Grafos

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    P["Prefijo / Query"] --> T["Trie: Autocompletar O(len)"]
    T --> I["Posting Lists ordenadas [2,5,9] ∩ [1,5,9]"]
    I --> R["Two-Pointer O(|A|+|B|) -> Base BM25"]
    G["Grafo Dirigido de Agente"] --> B["BFS (deque): Menor # saltos"]
    G --> D["DFS 3 Colores: GRAY en pila = Ciclo"]
```

### Analogía Clave
- **El índice de un manual técnico + Hilo de Ariadna con pintura fresca:**
  1. **Trie + Índice Invertido:** En vez de leer un libro entero de 1,000 páginas buscando `"agent"` y `"cache"`, el **Trie** completa el prefijo en `O(len(prefijo))` y te entrega dos listas ordenadas de números de página (*posting lists*). Dos dedos avanzan a la par sobre esas listas para hallar las páginas comunes en `O(|A| + |B|)`.
  2. **BFS (`collections.deque`):** Onda concéntrica sobre un estanque; explora todos los nodos a distancia 1, luego distancia 2, garantizando el **camino más corto en grafos sin pesos**.
  3. **DFS de 3 Colores (`WHITE`, `GRAY`, `BLACK`):**
     - **Blanco:** Habitación sin visitar.
     - **Gris (pintura fresca):** Habitación en la que **sigues adentro** (en la pila de recursión activa).
     - **Negro (pintura seca):** Habitación de la que ya saliste tras explorar todos sus pasillos. Si pisas pintura **Gris**, cerraste un ciclo real; si pisas **Negra**, solo llegaste a un cruce convergente (diamante DAG).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Intersección de Posting Lists ordenadas O(|A| + |B|):
   A = [2, 5, 9, 14]        i=0(2) < j=0(1) -> j++ | i=0(2) < j=1(5) -> i++
   B = [1, 5, 8, 9, 20]     5 == 5 -> emit 5, i++, j++ | ... | 9 == 9 -> emit 9!

2) DFS 3 Colores: Diamante DAG vs Ciclo Real:
   Diamante: A->B, A->C, B->D, C->D
     A(G) -> B(G) -> D(G -> N) -> B(N) -> C(G) -> ve D(BLACK) ✅ Sin ciclo!
   Ciclo:    A->B->C->A
     A(G) -> B(G) -> C(G) -> ve A(GRAY) 💥 ¡Arista de retroceso = CICLO!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿para qué implementar 3 colores en DFS si un solo `visited = set()` de booleanos me dice si volví a ver un nodo? ¡Y para intersecar dos listas en Python, `list(set(A) & set(B))` es una sola línea!"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Refutación a `visited = set()`:** Traza en pizarra el diamante `A -> B -> D` y `A -> C -> D`. Con un `set` binario, al llegar desde `C` hasta `D`, `D in visited` es `True` y tu detector grita **falso ciclo** en un flujo DAG completamente sano! En grafos dirigidos, solo `GRAY` distingue "ancestro activo en mi ruta actual" de "nodo ya cerrado en otra rama (`BLACK`)".
  2. **Refutación a `set(A) & set(B)`:** Construir `set(A)` y `set(B)` sobre posting lists de millones de IDs asigna tablas hash gigantes en RAM (`O(|A| + |B|)` memoria extra) y destruye el orden ascendente de `doc_id` que necesitas para unir múltiples términos y puntuar con BM25. El barrido con dos punteros usa `O(1)` de memoria extra, respeta el orden y puede arrancar por la lista más corta.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Prefijo existente vs palabra completa en Trie** | Insertas `"agentic"` y llamas `trie.search("agent")` o `autocomplete("")` | Los nodos `'a'-'g'-'e'-'n'-'t'` existen, pero `node.is_end` es `False`: `search("agent")` debe devolver `False` (y `starts_with("agent")` devolver `True`). En `autocomplete`, recolecta solo nodos donde `is_end == True`. |
| **2. Posting lists con `doc_id` repetidos o término ausente** | El doc `7` repite `"mcp"` 3 veces (`[7, 7, 7]`), o consultas `"mcp AND inexistente"` | El índice invertido debe guardar `doc_id` ordenados sin duplicar en la posting list (la frecuencia TF va en un mapa aparte para BM25); y si alguna lista es vacía `[]`, la intersección debe devolver `[]` inmediato sin recorrer la otra lista. |
| **3. BFS marcando `visited` al desencolar + grafo desconectado en DFS** | Grafo denso con `visited.add(v)` después de `q.popleft()`, o ciclo `X <-> Y` inalcanzable desde `"start"` | En BFS, si no marcas `visited` **al encolar** (`q.append(v)`), el mismo nodo entra múltiples veces a la cola y explota la memoria. En DFS de detección global de ciclos, debes iterar `for u in nodes: if color[u] == WHITE: dfs(u)`, y pintar `GRAY` **antes** de recorrer vecinos (atrapa auto-bucles `A -> A`). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Analiza este grafo dirigido de herramientas y este Trie antes de abrir el IDE:

```text
Grafo: start -> A,  start -> B,  A -> C,  B -> C,  X -> Y -> X
Trie:  insert("planner"); insert("plan")
```

Inspeccionas el nodo `C` al visitarlo desde `B` (tras haber explorado `start -> A -> C`), luego ejecutas detección de ciclos desde **todos** los nodos, y llamas `trie.search("pla")`:

- **A)** `C` está `GRAY` desde `B` (falso ciclo), el grafo es acíclico y `trie.search("pla") == True`
- **B)** `C` está `BLACK` al llegar desde `B` (diamante válido), el bucle `for` global detecta ciclo en `X -> Y -> X` porque `X` está `GRAY`, y `trie.search("pla") == False`
- **C)** BFS encuentra la ruta más corta `start -> C` con `visited` al desencolar sin duplicar nodos y `trie.search("pla") == True`
- **D)** El ciclo `X -> Y -> X` solo se detecta si también existe arista `start -> X`

*(Respuesta correcta: **B**. Abre ahora `week_00b_algorithms_dsa/alg_04_trie_and_inverted_index/starter.py` y continúa con `alg_05_bfs_dfs_and_cycle_detection/starter.py`).*
