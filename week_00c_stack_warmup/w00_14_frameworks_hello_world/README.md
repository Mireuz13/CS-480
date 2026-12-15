# `w00_14` — Hola Mundo en Frameworks Agénticos: OpenAI Agents SDK y LangGraph (`w00_14_frameworks_hello_world`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `openai-agents` / `langgraph` *(live+mock)* · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Construir un agente mínimo con 1 herramienta (`lookup_order`) bajo la abstracción declarativa de **OpenAI Agents SDK** y un grafo de 2 nodos + *conditional edge* estilo **LangGraph**, verificables 100% offline mediante runtimes deterministas y adaptables a los SDK reales.

## ¿Qué se rompe en producción sin esto?
Si saltas directo a un framework sin entender sus primitivas internas (bucle *turn-based* de tool-calling vs. grafo de estado con transiciones condicionales), no puedes escribir tests offline sin API keys, ni evitar bucles infinitos cuando un nodo vuelve a llamar al agente sin actualizar el estado.

```text
  Estilo OpenAI Agents SDK:
    user_input ──▶ planner.decide() ──[tool_name="lookup_order"]──▶ tool.fn() ──▶ planner.decide() ──▶ final_output

  Estilo LangGraph (2 nodos + conditional edge):
    START ──▶ [agent] ──(¿order_id sin tool_output?)──▶ Sí ──▶ [tools] ──┐
                 ▲                                                        │
                 └────────────────────────────────────────────────────────┘
                 └──▶ No ──▶ END ("__end__")
```

## Contrato de Clases y Funciones (`starter.py`)

1. Herramienta compartida:
   - `lookup_order(order_id: str) -> str`: busca en `ORDER_DB` (normalizando a mayúsculas/sin espacios) y retorna el estado de la orden (o `"Order {id} not found."`).

2. Estilo **OpenAI Agents SDK**:
   - `ToolSpec`, `SimpleAgentSpec`, `ModelTurnDecision`, `AgentStep`, `AgentRunResult`, `AgentPlannerProtocol`.
   - `build_order_agent_spec(model: str = "gpt-4o-mini") -> SimpleAgentSpec`: agente `"OrderSupportAgent"` con la herramienta `lookup_order`.
   - `run_openai_style_agent(agent, user_input, *, planner, max_turns=5) -> AgentRunResult`: ejecuta el ciclo acotado de decisión -> herramienta -> observación -> respuesta final (`ValueError` si herramienta desconocida, `RuntimeError` si excede `max_turns`).
   - `to_openai_sdk_agent(spec) -> Any`: importa perezosamente `agents` (`openai-agents`) y construye un `agents.Agent` real (o lanza `ImportError` claro si falta).

3. Estilo **LangGraph**:
   - `END = "__end__"` y `AgentGraphState(TypedDict)`.
   - `MiniStateGraph` + `CompiledMiniGraph`: soporta `add_node`, `set_entry_point`, `add_edge`, `add_conditional_edges`, `compile()` (validando nodos y entrada) e `invoke(state, *, max_steps=20)` con copia defensiva y protección contra ciclos infinitos (`RuntimeError`).
   - `build_order_langgraph() -> CompiledMiniGraph`: grafo con 2 nodos (`"agent"` y `"tools"`) y arista condicional desde `"agent"`:
     - Si detecta `ORD-\d+` y aún no hay `tool_output` → va a `"tools"` (ejecuta `lookup_order`) y regresa a `"agent"`.
     - Si ya existe `tool_output` o no hay `order_id` → formula `answer` y termina en `END`.
   - `to_real_langgraph() -> Any`: importa perezosamente `langgraph.graph` y compila el mismo grafo en LangGraph real (o lanza `ImportError` claro si falta).

## Casos Borde que tu Código Debe Resistir
- Consulta sin número de orden (`"Hola, ¿qué horario tienen?"`): el grafo debe tomar la rama directa a `END` sin invocar `"tools"`.
- Herramienta inexistente devuelta por el planner (`ValueError`) o bucle sin salida (`max_turns` / `max_steps` lanzando `RuntimeError`).
- Grafo mal configurado sin *entry point* o apuntando a un nodo inexistente lanzando `ValueError` en `compile()`.
- Ausencia de `openai-agents` o `langgraph` en `.venv`: todos los tests `-m "not live"` pasan sin saltos, y `to_openai_sdk_agent` / `to_real_langgraph` fallan limpiamente con `ImportError` informativo.

## Cómo Probar tu Solución

```bash
# Tests deterministas offline (funciona sin openai-agents, langgraph ni API key):
uv run pytest week_00c_stack_warmup/w00_14_frameworks_hello_world/test_solution.py -v -m "not live"

# Opcional: ejecutar pruebas live si instalaste --extra agents y configuraste OPENAI_API_KEY:
uv run pytest week_00c_stack_warmup/w00_14_frameworks_hello_world/test_solution.py -v
```
