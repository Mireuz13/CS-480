# Cápsula OpenMAIC (20 min): Planificación en DAGs, Enrutamiento A* y Beam Search

- **Curso:** CS-480 · **Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un planificador agéntico eficiente separa dependencias paralelas con Kahn por oleadas (`in_degree == 0`), enruta herramientas/modelos al menor costo garantizado con Dijkstra/A* (solo con heurística admisible `h(n) <= h*(n)`), y poda árboles combinatorios de razonamiento combinando Backtracking con Beam Search de ancho `k`.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00b_algorithms_dsa/alg_06_dag_topological_sort/starter.py`, `alg_07_dijkstra_and_astar/starter.py` y `alg_08_backtracking_and_beam_search/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prototipo (3 pasos secuenciales, 1 solo LLM):
  for step in plan: run(step)                  ──► Tarda 6 s pero funciona ✅
  exploración completa DFS (b=5, d=4)          ──► 625 nodos ✅

En producción (DAG de 20 tools + Tree of Thoughts b=5, d=8):
  1) Ejecutar en serie sin oleadas de Kahn     ──► 💥 Latencia 8x peor (y un ciclo cuelga el worker)
  2) Enrutador A* con h(n) > h*(n)             ──► 💥 Elige ruta de 11 centavos existiendo una de 5
  3) ToT con DFS exhaustivo vs Greedy (k=1)    ──► 💥 5^8 = 390,625 llamadas LLM (quiebra) o k=1 falla
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **3 motores en serie**:
  1. **Kahn por Oleadas** (`fan-out` paralelo `[T1, T2, T3]` -> `fan-in` `[T4]`).
  2. **A\*** (`f(n) = g(n) + h(n)` con un cono enfocado hacia la meta vs Dijkstra en círculo).
  3. **Beam Search (`k=2`)** podando un árbol de pensamientos de 390k ramas a un haz estrecho.

### Guion de Voz (Profesor IA)
> "Cuando un agente planifica, no ejecuta una lista lineal: coordina grafos de herramientas que pueden correr en paralelo, elige qué modelo o API ofrece la ruta más barata hasta el objetivo, y explora múltiples cadenas de pensamiento sin arruinar tu presupuesto. Si ejecutas todo en serie, inflas la latencia; si tu heurística en A* miente por exceso, pierdes la ruta óptima; y si no podas el árbol de pensamientos con Beam Search, tu factura de tokens explota exponencialmente."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Tres Motores de Planificación

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    DAG["DAG de Subtareas"] -->|"Kahn: in_degree == 0"| W["Oleadas Paralelas W1 -> W2"]
    RT["Grafo Tools / LLMs"] -->|"A*: f(n) = g(n) + h(n)"| OPT["Ruta Mínima Costo/Latencia"]
    TOT["Árbol de Pensamientos"] -->|"Backtracking + Beam Width k"| BEST["Top-k Planes Acotados"]
```

### Analogía Clave
- **Orquesta + GPS con brújula honesta + Expedición con oxígeno limitado:**
  1. **Ordenamiento Topológico de Kahn por Oleadas (`in_degree`):** En una cocina, todos los pasos sin ingredientes previos (`in_degree == 0`) se cocinan **en paralelo en la Oleada 1**. Al terminar, restan `-1` a sus dependientes; quienes caen a `0` entran juntos en la **Oleada 2**. Si al vaciarse la cola quedaron nodos pendientes, hay una dependencia circular imposible (ciclo).
  2. **Dijkstra vs A\* (`f(n) = g(n) + h(n)`):** Dijkstra solo mide el costo ya gastado `g(n)` y busca a ciegas en todas direcciones. **A\*** suma una estimación optimista `h(n)` hasta la meta. Si `h(n)` **nunca sobreestima** el costo real restante (*heurística admisible*), A\* llega al óptimo expandiendo muchos menos nodos (y si `h(n) == 0`, A\* equivale a Dijkstra).
  3. **Backtracking vs Beam Search (ancho `k`):** *Backtracking* corta en seco cualquier rama que viole una restricción dura y retrocede (exacto, pero exponencial en el peor caso). *Beam Search* avanza nivel por nivel manteniendo solo los **`k` mejores caminos parciales** (*beam width*), acotando el costo a `O(d * k * b)`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Kahn por Oleadas (¡snapshot del nivel, no cola plana!):
   A -> C,  B -> C,  C -> D
   Oleada 1: snapshot [A, B] (in_degree==0) ──► ambos decrecen C a 0
   Oleada 2: snapshot [C]                   ──► decrece D a 0
   Oleada 3: snapshot [D]                   ──► processed == 4 == V ✅ (sin ciclo)

2) A* con heapq (relajación y lazy deletion):
   heappush(pq, (g + h(start), 0, start))
   al hacer heappop: (f, g, u)
     if g > best_g[u]: continue    # Entrada obsoleta en heap!
     if u == goal: return g        # ¡Óptimo garantizado SOLO al hacer pop!

3) Beam Search (k=2, d=3):
   Nivel 0: [estado_0] -> expande hijos -> puntúa -> conserva Top-2 -> Nivel 1 -> ...
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si le doy a A\* una heurística agresiva como `h(n) = 3 * costo_estimado` llega mucho más rápido a la meta expandiendo menos nodos, ¿no conviene siempre? ¡Y en Dijkstra/A\*, si ya vi `Goal` al explorar un vecino, por qué no retorno de inmediato en el `for` sin esperar al `heappop`?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `h(n)` sobreestimada rompe A\*:** Traza `Start --(1)--> Fast --(10)--> Goal` (total `11`) vs `Start --(3)--> Cheap --(2)--> Goal` (total `5`). Si inflas `h(Cheap) = 20` (inadmisible porque el costo real restante es `2`), `f(Cheap) = 23` y `f(Fast) = 1`. A\* expande `Fast` primero y luego saca `Goal` con costo `11 < 23`, ¡entregando una ruta **más del doble de cara**!
  2. **Por qué terminar al hacer `heappop`, no `heappush`:** El primer camino que *toca* `Goal` puede tener costo `11`, mientras otro camino en el heap (`f=5`) aún no se ha expandido. Solo cuando `Goal` sale como **mínimo absoluto del `heappop`** sabes que ninguna ruta pendiente en el heap tiene menor `g + h`.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Ciclo aislado en Kahn con nodos raíz válidos** | `A -> B` y componente separado `C <-> D` | `A` y `B` sí entran en la cola y salen en Oleadas 1 y 2 (`processed = 2`), pero `C` y `D` nunca llegan a `in_degree == 0`. Al terminar, **verifica `processed != len(nodes)`** y lanza `ValueError` / `CycleError` en vez de devolver un plan parcial. |
| **2. Marcar `visited` al hacer `heappush` o aceptar pesos negativos en Dijkstra/A\*** | `Start->Goal (10)`, `Start->B (2)`, `B->Goal (3)` o una arista de costo `-5` | En Dijkstra/A\*, marcar `visited` al empujar bloquea la mejora posterior `2 + 3 = 5 < 10`: usa `dist[v] > new_g` y filtra obsoletos al hacer `heappop` (`if g > dist[u]: continue`). Además, valida `weight >= 0` al construir aristas: Dijkstra/A\* fallan con pesos negativos. |
| **3. Beam Search sin poda de restricciones ni control de `beam` vacío** | `beam_width = 2`, todas las ramas del nivel 2 violan restricciones duras o `beam_width <= 0` | En *Tree of Thoughts*, si un estado parcial viola una restricción invariante, descártalo temprano (estilo *Backtracking*) antes de ocupar un cupo del Top-`k`. Si todos los candidatos mueren antes de llegar a profundidad `d` o `k <= 0`, devuelve vacío/fallo limpio sin `IndexError`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes un enrutador A\* de herramientas (`h(Start)=0`, `h(Goal)=0`):

```text
Aristas (costo > 0):
  Start --(1)--> Tool_A --(10)--> Goal    [costo real = 11]
  Start --(3)--> Tool_B --(2)-->  Goal    [costo real = 5]

Configuración heurística:  h(Tool_A) = 0,   h(Tool_B) = 20   (¡ALERTA: costo real restante es 2!)
```

¿Qué ocurre cuando ejecutas A\* con prioridad `f(n) = g(n) + h(n)` y qué pasa en Kahn si tienes `T1 -> T3`, `T2 -> T3`?

- **A)** A\* siempre devuelve el óptimo `5` porque `Goal` tiene `h(Goal) = 0`; Kahn produce 3 oleadas `[T1], [T2], [T3]`
- **B)** A\* saca `Goal` primero por `Tool_A` con costo subóptimo **`11`** porque `h(Tool_B) = 20` violó admisibilidad (`f=23 > 11`); Kahn agrupa `[[T1, T2], [T3]]` en 2 oleadas paralelas
- **C)** A\* entra en bucle infinito entre `Tool_A` y `Tool_B`; Kahn devuelve `[[T1, T2, T3]]`
- **D)** Dijkstra (`h=0`) tampoco encuentra el costo `5` porque `Start -> Tool_A` cuesta `1 < 3`

*(Respuesta correcta: **B**. Abre ahora `week_00b_algorithms_dsa/alg_06_dag_topological_sort/starter.py`, y continúa con `alg_07_dijkstra_and_astar/starter.py` y `alg_08_backtracking_and_beam_search/starter.py`).*
