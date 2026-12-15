# PS-090 · Minimal Context Handoff (`minimal_context_handoff`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `easy`

## Problema
Pasar todo el historial bruto de 50 mensajes a un subagente especialista desperdicia tokens, degrada atención y filtra credenciales/PII. Construye un compresor higiénico de handoff que entregue **solo el contexto mínimo accionable** dentro de `token_budget`.

## Contrato Técnico
Implementa en `starter.py`:
1. `redact_sensitive_tokens(text: str) -> tuple[str, int]`:
   Enmascara claves API (`sk-...`), tokens `Bearer ...` y correos electrónicos (`user@domain.tld`) devolviendo `(texto_limpio, num_redacciones)`.
2. `extract_critical_ids(text: str) -> list[str]`:
   Extrae en orden único identificadores críticos tipo `INV-123`, `ORD-456`, `TKT-789`, `TX-12`, `DEP-99`.
3. `build_minimal_handoff(turns, target_domain, *, token_budget=60) -> HandoffBrief`:
   - Filtra turnos marcados o detectados como saludo/chitchat/off-topic sin IDs ni relevancia para `target_domain`.
   - Redacta secretos/PII en los mensajes conservados.
   - Respeta estrictamente `estimated_tokens <= token_budget` (conteo por palabras separadas por espacio).
   - Garantiza que `preserved_ids` retenga todos los IDs críticos relevantes detectados.
