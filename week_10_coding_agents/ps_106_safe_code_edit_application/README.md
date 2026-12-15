# PS-106 · Apply the Model's Edit Without Mangling the File (`safe_code_edit_application`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un `str.replace()` ingenuo destruye repositorios en producción: muta ocurrencias duplicadas en silencio, cambia finales `\r\n` por `\n` o deja archivos corruptos cuando falla la 2.ª edición de un lote.

## Contrato Técnico
Implementa en `starter.py`:
1. `apply_edit(content: str, edit: TextEdit) -> EditOutcome`:
   - Rechaza `edit.old_text == ""` con `EditError`.
   - Detecta y preserva finales de línea (`\r\n` vs `\n`).
   - Busca coincidencia exacta: si aparece `1` vez la aplica; si aparece `> 1` veces y `replace_all=False` lanza `EditError` por ambigüedad; si `replace_all=True` reemplaza todas.
   - Si no hay match exacto (`0`), aplica fallback seguro normalizando espacios/tabs al final de línea (*trailing whitespace*) línea a línea; exige match único (salvo `replace_all=True`), y si sigue sin encontrarse lanza `EditError`.
2. `apply_edits_atomic(path: Path, edits: Sequence[TextEdit]) -> EditOutcome`:
   - Lee el archivo preservando bytes/`\r\n`, aplica todo el lote en memoria y solo escribe a disco si **todas** las ediciones tienen éxito (rollback implícito ante error).
