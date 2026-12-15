# `#39` — Trim the Conversation, Keep the System Prompt (`ps_039_trim_conversation_keep_system`)

- **Semana:** `week_02_context_engineering` · **Modo:** `implement` · **Stack:** `agent` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Recortar turnos antiguos de una conversación para mantenerse dentro de `max_tokens` conservando siempre intacto el `system` prompt inicial, preservando los turnos más recientes y manteniendo indivisibles los bloques `assistant(tool_calls) -> tool(results)`.

## ¿Qué se rompe en producción sin esto?
Un recorte ingenuo tipo `messages[-N:]` amputa el `system` prompt de la cabecera o corta justo entre una llamada a herramienta y su resultado `role="tool"`, disparando un error `HTTP 400 Bad Request` en la API del modelo por mensajes `tool` huérfanos o `tool_calls` sin respuesta:

```text
Historial: [0: sys] [1: u1] [2: a(tc1,tc2)] [3: tool(tc1)] [4: tool(tc2)] [5: a_final] [6: u2]
Grupos:    SYS=[0]  | G1=[1] |      G2=[2, 3, 4] (atómico!)       |  G3=[5]  |  G4=[6]

❌ Recorte ciego por mensajes:  [sys, tool(tc2), a_final, u2]   ──► tool(tc2) huérfano (HTTP 400!)
✅ Recorte atómico por grupos:  G2 no cabe entero -> expulsa G2+G1 ──► [sys, a_final, u2] ✅
```

## Contrato de Clases y Funciones (`starter.py`)

1. `TokenCounter` (Callable `[[Mapping[str, Any]], int]`): estimador por mensaje inyectable.
2. `TrimResult`: dataclass con `messages`, `total_tokens`, `available_budget`, `system_tokens`, `kept_messages`, `evicted_messages` y `evicted_groups`.
3. `estimate_message_tokens(message: Mapping[str, Any]) -> int`:
   - Estima los tokens de un mensaje incluyendo `role`, `content`, `tool_calls`, `tool_call_id` y overhead fijo por mensaje (`MESSAGE_OVERHEAD_TOKENS = 4`).
4. `group_atomic_turns(messages: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[list[dict[str, Any]]]]`:
   - Separa el prefijo inicial de mensajes `role == "system"` (fijo/intocable).
   - Agrupa el resto en unidades atómicas: un mensaje `assistant` con `tool_calls` junto con **todas** sus respuestas consecutivas `role == "tool"` forman un único bloque indivisible. Descarta resultados `tool` huérfanos o bloques `assistant(tool_calls)` incompletos.
5. `trim_conversation_with_report(messages, *, max_tokens, reserve_output_tokens=0, token_counter=None) -> TrimResult` y `trim_conversation(...) -> list[dict[str, Any]]`:
   - Calcula `available_budget = max_tokens - reserve_output_tokens`.
   - Lanza `ValueError` si `max_tokens <= 0`, `reserve_output_tokens < 0`, `reserve_output_tokens >= max_tokens`, o si el `system` prompt inicial excede por sí solo `available_budget`.
   - Recorre los grupos atómicos desde el más reciente hacia el más antiguo acumulando mientras `total_tokens <= available_budget` (al primer grupo que no cabe, detiene el bucle para mantener una cola cronológica contigua).
   - Retorna copias profundas sin mutar `messages`.

## Casos Borde que tu Código Debe Resistir
- Bloque `assistant` con 2+ `tool_calls` donde solo cabría 1 de sus `tool` results: expulsa el bloque entero (`assistant` + todos los `tool`) sin dejar `tool` huérfano ni `assistant` sin respuestas.
- Mensajes `assistant(tool_calls)` con `content: None` (formato estándar OpenAI).
- Conversación sin mensaje `system` inicial.
- Entrada corrupta con un mensaje `role="tool"` huérfano previo o un `assistant(tool_calls)` con respuestas faltantes: nunca debe propagar huérfanos ni bloques rotos al resultado.
- `reserve_output_tokens` descontado correctamente del presupuesto neto de entrada (`available_budget`).
- `system` prompt mayor que `available_budget`: lanza `ValueError` explícito.

## Cómo Probar tu Solución

```bash
.venv/bin/pytest week_02_context_engineering/ps_039_trim_conversation_keep_system -v -m "not live"
```
