# `#69` — Compact a Long Conversation Without Losing the Decision (`ps_069_compact_long_conversation`)

- **Semana:** `week_02_context_engineering` · **Modo:** `implement` · **Stack:** `live` (`httpx` + `MockTransport`) · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Compactar historiales conversacionales largos que superan el presupuesto de tokens extrayendo una **memoria estructurada** (`decisions`, `constraints`, `entities`, `open_questions`) vía protocolo `CompactionSummarizer` (mock determinista o LLM real) y preservando intactos el `system_prompt` y los últimos `K` grupos atómicos de turnos.

## ¿Qué se rompe en producción sin esto?
En sesiones largas de agentes (Paper 05 *MemGPT*), recortar el pasado a ciegas borra decisiones ya acordadas (*"usaremos PostgreSQL 16 en eu-west-1, tope \$200/mes"*), resumir en prosa libre degrada restricciones tras 2–3 iteraciones (*lossy summary-of-summary*) y cortar sin respetar grupos `assistant(tool_calls) -> tool` deja mensajes `tool` huérfanos que provocan errores HTTP `400`.

```text
Historial excedido (> max_input_tokens):
  [0: system] [1..N-K: turnos viejos / memoria previa] [N-K+1..N: últimos K grupos atómicos]
       │                         │                                       │
       │            summarizer.summarize(evicted, prior_memory)          │
       │                         ▼                                       │
       ▼         [COMPACTED_MEMORY] {decisions, constraints,             │
  [0: system]  +   entities, open_questions}                    +   [cola intacta <= budget]
```

## Contrato de Tipos y Funciones (`starter.py`)

1. **Estructuras y Protocolo (ya definidos en `starter.py`):**
   - `COMPACTION_TAG = "[COMPACTED_MEMORY]"`
   - `CompactedMemory`: `decisions`, `constraints`, `entities`, `open_questions` (`tuple[str, ...]`) y `turns_compacted: int`.
   - `CompactionResult`: `messages`, `memory`, `compacted`, `evicted_count`, `total_tokens`.
   - `CompactionSummarizer` (`Protocol`): `.summarize(evicted_messages, *, prior_memory=None, max_summary_tokens=256) -> CompactedMemory`.

2. **Funciones y Cliente a Implementar:**
   - `estimate_message_tokens(message) -> int` y `estimate_messages_tokens(messages) -> int`: estimación determinista (`4 + ceil(chars / 4)` por mensaje contabilizando `role`, `content`, `tool_calls`, `tool_call_id` y `name`).
   - `parse_compacted_memory(content: str) -> CompactedMemory | None` y `format_memory_message(memory: CompactedMemory) -> dict[str, Any]`.
   - `merge_memories(prior: CompactedMemory | None, incoming: CompactedMemory) -> CompactedMemory`: combina memorias preservando orden y deduplicando insensiblemente a mayúsculas/espacios.
   - `group_atomic_turns(messages) -> list[list[dict[str, Any]]]`: agrupa cada `assistant` con `tool_calls` junto con todos sus mensajes `role="tool"` consecutivos sin mutar las entradas.
   - `OpenAICompactionSummarizer.summarize(...)`: envía petición `POST /chat/completions` vía `httpx.Client(transport=...)`, limpia fences Markdown y construye `CompactedMemory`.
   - `compact_conversation(messages, *, summarizer, max_input_tokens, keep_recent_groups=2, max_summary_tokens=256) -> CompactionResult`.

## Casos Borde que tu Código Debe Resistir
- Conversación que ya cabe dentro de `max_input_tokens`: retorna copia sin mutar ni invocar al `summarizer` (`compacted=False`).
- Corte de cola que caería en medio de `[assistant(tool_calls), tool_1, tool_2]`: el grupo atómico completo se mueve o permanece junto sin dejar resultados `tool` huérfanos.
- Re-compactación iterativa: detecta un `[COMPACTED_MEMORY]` previo, lo pasa como `prior_memory` y emite **un único** bloque de memoria fusionado (nunca apila múltiples bloques).
- Presupuesto imposible (menor que `system_prompt` + la memoria mínima requerida): lanza `ValueError` explícito.

## Cómo Probar tu Solución

```bash
# Pruebas deterministas offline (protocolo mock + httpx.MockTransport):
uv run pytest week_02_context_engineering/ps_069_compact_long_conversation/test_solution.py -v -m "not live"

# Prueba real opcional (requiere OPENAI_API_KEY en el entorno):
OPENAI_API_KEY=sk-... uv run pytest week_02_context_engineering/ps_069_compact_long_conversation/test_solution.py -v -m "live"
```
