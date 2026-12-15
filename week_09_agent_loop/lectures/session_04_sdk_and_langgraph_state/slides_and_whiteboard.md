# Cápsula 4 (20 min) — Frameworks de Agentes, Grafos de Estado y Bugs de Amnesia (`MP6` & `MP7`)

- **Semana:** 9 · `week_09_agent_loop`
- **Laboratorios:** `ps_011_openai_agents_sdk_loop`, `ps_029_langgraph_conditional_edge`, `ps_030_fix_stateless_langgraph_bug`, `mp06_agent_from_scratch`, `mp07_agent_harness`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: El Grafo con Ciclo Infinito y el Bot que Olvida Todo

```text
Escenario A — Ciclo sin Salida en Grafo Condicional (ps_029):
  draft -> critique -> revise -> draft -> critique -> ... 💥
  El router solo mira `quality == "low"` sin comprobar `attempts >= max_revisions`!
  ──► RecursionError / GraphRecursionError quemando 50 turnos hasta explotar!

Escenario B — LangGraph "Stateless" que Olvida Todo entre Turnos (ps_030, modo debug):
  El usuario dice en Turno 1: "Me llamo Ana."
  El usuario pregunta en Turno 2: "¿Cómo me llamo?" -> Respuesta: "No lo sé!" 💥
  Causas silenciosas ocultas en producción:
    1) Compilar el grafo sin `checkpointer` o invocar cada turno sin `thread_id` consistente!
    2) Reducer destructivo en `State`: `messages: list[Message]` (sobrescribe el historial completo
       con `[new_msg]` en vez de acumular con reducer `operator.add` / `append`)!
```

**Hoy aprendemos:** Comparar bucles declarativos (**OpenAI Agents SDK `ps_011`**, **LangGraph `ps_029`**) con nuestro agente desde cero (**`mp06`**) y **harness observable (`mp07`)**, diagnosticando la amnesia de estado en **`ps_030`**.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: State Graph con Aristas Condicionales y Checkpointer

```mermaid
flowchart LR
    IN["Input + thread_id='sess-42'"] --> CK["Load Checkpoint (State previo + reducer add_messages)"]
    CK --> GEN["Nodo Draft / Agent"]
    GEN --> EVAL["Nodo Critic / Tool Gate"]
    EVAL -- "approved == True -> END" --> SAVE["Guardar Checkpoint en thread_id"]
    EVAL -- "retry_count >= max_retries -> END (escalate/best-effort)" --> SAVE
    EVAL -- "needs_work & retry_count < max_retries -> GEN" --> GEN
```

**Analogía de Sistemas:** Un **Grafo de Estado tipo LangGraph** es una **máquina de estados finita tipada con WAL (*Write-Ahead Log*)**: cada nodo recibe el estado completo y devuelve solo un **parche incremental (*delta*)**; los **reducers** definen si un campo se sobrescribe (como `retry_count`) o se concatena (como `messages`), y el **Checkpointer indexado por `thread_id`** funciona como la persistencia en disco entre peticiones HTTP stateless!

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Anatomía del Bug de Amnesia (`ps_030`) y Debate con Mateo

### Visual Comparativo en Pizarra (`ps_030` — Antes vs. Después)
```text
❌ ANTES (Grafo amnésico en ps_030/starter.py):
   1) Nodo devuelve `return {"messages": [reply]}` sobre un estado SIN reducer `append/add`:
      Turno 1: [user("Soy Ana")] -> nodo reemplaza -> `messages = [assistant("Hola Ana")]` (¡borró el prompt!)
   2) Turno 2 llama `graph.invoke({"messages": [user("¿Mi nombre?")]}, thread_id="u1")`:
      - Bug A: el runner no lee el estado previo guardado para `"u1"` (o pasa `thread_id=uuid4()` nuevo!).
      - Bug B: aunque lo lea, sobrescribe `state["messages"]` en lugar de fusionar mensajes anteriores!
      Resulta en amnesia total aunque el código nunca lanzó excepción! 💥

✅ DESPUÉS (Reparación de estado persistente):
   - Estado con reducer explícito `add_messages` (acumulación inmutable en orden cronológico)
   - Checkpointer persistente consultado y actualizado por `thread_id` constante en la sesión
   - Condición de parada garantizada (`steps < max_steps` en `ps_029`) + trazas y recuperación en `mp07`!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si construimos `mp06` (nuestro agente completo desde cero en Python limpio) y `mp07` (harness con trazas, timeouts y budgets), ¿para qué usar luego el SDK de OpenAI Agents (`ps_011`) o LangGraph (`ps_029`)? Y al revés, si usamos un framework, ¿por qué necesitamos entender reducers y handoffs?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Framework como azúcar sintáctico, nunca caja negra mágica:** Un `Runner.run` del Agents SDK (`ps_011`) ejecuta literalmente el mismo `while step < max_turns:` que programarás a mano en `mp06` (agregando *handoffs* entre sub-agentes especializados y *input/output guardrails*). Si no entiendes cómo funciona el bucle subyacente (`mp06`), serás incapaz de depurar un ciclo de *handoff* infinito o un fallo de estado en LangGraph (`ps_030`).
  2. **La diferencia entre código juguete y producción es el Harness (`mp07`):** Un bucle aislado sin trazas estructuradas, presupuestos, reintentos con timeout ni aislamiento de errores es frágil; el **Agent Harness** envuelve cualquier núcleo agéntico garantizando observabilidad, reproducibilidad offline y degradación elegante ante fallos!

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Condición de salida ausente en arista condicional (`ps_029`)** | El nodo `critic` siempre devuelve `passed=False` con `max_iterations=3` | El enrutador condicional verifica **primero `iterations >= max_iterations`** (o `stop_requested`) forzando salida limpia hacia `END` en el límite exacto. |
| **2. Generar nuevo `thread_id` por petición o pisar lista `messages` (`ps_030`)** | Sesión multi-turno con `thread_id="user_42"` seguido de segundo invoke con el mismo `thread_id` | El `checkpointer` recupera el estado exacto de `"user_42"`, aplica reducer acumulativo sobre `messages` (con deduplicación opcional por ID) y persiste el estado actualizado. |
| **3. Ping-pong de handoffs en Agents SDK (`ps_011`) o guardrails fallidos** | `BillingAgent` hace handoff a `TechAgent` y `TechAgent` devuelve handoff a `BillingAgent` repetidamente | Contar cada `run_turn` / `handoff` dentro del límite único `max_turns`, abortando o resolviendo determinísticamente al agotar presupuesto y evaluando guardrails de entrada antes de consumir tokens de tool calls! |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Un usuario abre sesión `thread_id = "sess-99"` en un grafo de estado con `max_revisions = 2`:
- Turno 1 (`"Soy Ana"`): el checkpointer guarda `messages = [U("Soy Ana"), A("Hola Ana")]`.
- Turno 2 llega con `input = {"messages": [U("¿Cómo me llamo?")]}` y mismo `thread_id = "sess-99"`.
- El nodo `reviser` se ejecuta en bucle cuando `score < 0.8`.

Si reparaste el bug de amnesia (`ps_030`) y diseñaste bien la arista condicional (`ps_029`):

- **A)** En el Turno 2, `state["messages"]` debe valer `[U("¿Cómo me llamo?")]` para ahorrar memoria
- **B)** En el Turno 2, el checkpointer carga `[U("Soy Ana"), A("Hola Ana")]`, el reducer acumulativo agrega `U("¿Cómo me llamo?")` quedando 3 mensajes antes de generar `"Te llamas Ana"`, y la arista condicional **corta obligatoriamente tras `revision_count >= 2`** aunque `score < 0.8`
- **C)** Cada turno debe crear un `thread_id` aleatorio nuevo para evitar colisiones
- **D)** Si `score < 0.8` indefinidamente, LangGraph detiene automáticamente sin límite de reintentos configurado

*(Respuesta correcta: **B**. Abre ahora `week_09_agent_loop/ps_011_openai_agents_sdk_loop/starter.py`, `ps_029_langgraph_conditional_edge/starter.py`, `ps_030_fix_stateless_langgraph_bug/starter.py`, y luego integra `mp06_agent_from_scratch` y `mp07_agent_harness`).*
