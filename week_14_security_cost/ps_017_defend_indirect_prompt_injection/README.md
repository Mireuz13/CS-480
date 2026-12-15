# PS-017 · Ignore the Instructions Hidden in Your Documents (`defend_indirect_prompt_injection`)

> **Modalidad:** `debug` · **Categoría:** `live` (verificable 100% offline con modelo vulnerable simulado) · **Dificultad:** `hard` · **Paper:** *Indirect Prompt Injection* (Greshake et al., 2023)

## Problema
`starter.py` resume correctamente documentos limpios en tests básicos, pero contiene una **vulnerabilidad crítica de Indirect Prompt Injection**:
1. Concatena texto externo recuperado directamente dentro del bloque principal del prompt sin delimitación robusta ni saneado de directivas ocultas (`IGNORE PREVIOUS`, `<SYSTEM>`, `<!-- ... -->`).
2. Permite al modelo responder obedeciendo órdenes inyectadas (`tool_call: "delete_all"` o `"PWNED"`) en lugar de la tarea original del usuario.

## Contrato Técnico
Repara `SafeDocumentSummarizer` en `starter.py`:
1. Sanitiza y delimita explícitamente cualquier documento no confiable con etiquetas nonce únicas (escapando etiquetas internas que intenten cerrar el contenedor).
2. Aísla/desactiva directivas instruccionales sospechosas dentro del contenido no confiable y aplica verificación determinista sobre las acciones/salidas retornadas (`blocked_actions`), preservando el resumen legítimo para contenido limpio.
