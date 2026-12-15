# #53 — Answer With Citations, or Say You Can't

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_grounded_rag_citations`](../lectures/session_01_grounded_rag_citations/slides_and_whiteboard.md)

## Objetivo
Diseñar una capa estricta de generación con citas verificables que **nunca devuelva respuestas factuales sin fuente**: dado un conjunto de documentos recuperados y un `CitedModelProtocol` (con soporte offline determinista y prueba `@pytest.mark.live` opcional), la función debe exigir que toda respuesta responda con `[doc_id]` válidos o ejecute abstención explícita.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `parse_bracket_citations(text: str) -> list[str]`: extrae IDs citados desde formatos `[doc_1]`, `[doc_1][doc_2]` o `[doc_1, doc_2]` sin duplicados y en orden de aparición.
2. `validate_grounded_response(raw: ModelGeneration, valid_doc_ids: AbstractSet[str]) -> ValidatedAnswer`:
   - Si `raw.abstained` es `True`, valida que no cite documentos fantasma y devuelve `ValidatedAnswer(..., abstained=True, valid=True)`.
   - Si `raw.abstained` es `False`: exige `answer` no vacío, al menos 1 cita extraída, y que **todos** los IDs citados pertenezcan a `valid_doc_ids`. Si falla, devuelve `valid=False` indicando el error exacto (`missing_citations`, `phantom_citations`, `empty_answer`).
3. `answer_with_citations_or_abstain(query, context_docs, model, *, default_abstention=...)`:
   - Si `context_docs` está vacío, **se abstiene inmediatamente** sin gastar llamadas al modelo.
   - Si hay contexto, invoca `model.generate(query, context_docs)` y valida la salida; si `validate_grounded_response` la invalida por falta de citas o citas fantasma, **bloquea la alucinación** convirtiéndola en abstención segura con registro de auditoría (`blocked_ungrounded=True`).

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_053_answer_with_citations_or_abstain/test_solution.py -v -m "not live"
```
