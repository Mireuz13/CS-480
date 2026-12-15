# #79 — Decide When Two Documents Disagree

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_conflicting_docs_autopsy`](../lectures/session_03_conflicting_docs_autopsy/slides_and_whiteboard.md)

## Objetivo
Implementar un **árbitro determinista de conflictos documentales**: cuando dos o más documentos recuperados contradicen una cifra, regla o hecho, el sistema debe aplicar jerarquía estricta de **autoridad > recencia** (para consultas vigentes) o **anclaje histórico por año** (para preguntas explícitamente históricas), ordenar fechas con seguridad frente a `published_at=None`, **nunca promediar** valores contradictorios y **nunca romper empates reales usando el coseno**.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `parse_iso_date(raw: date | str | None) -> date | None`: convierte cadenas ISO (`YYYY-MM-DD`) u objetos `date` validando formatos inválidos, devolviendo `None` sin lanzar `TypeError` si no hay fecha.
2. `extract_historical_year(query: str) -> int | None`: detecta consultas ancladas en un año pasado (ej. `"en 2012"`, `"in 2019"`, `"during 2020"`).
3. `resolve_document_conflict(query, claims, *, explicit_target_year=None)`:
   - Agrupa/ordena reclamos por `(authority_rank ascendente, fecha descendente)` — documentos sin fecha (`None`) siempre quedan debajo de fechas explícitas.
   - Si existe año histórico objetivo (`explicit_target_year` o detectado en `query`), filtra/prioriza documentos cuyo año de vigencia no supere al año consultado (y elige la edición más cercana a ese año dentro de la mayor autoridad) para no sobrescribir historia con datos de 2025.
   - Si el conjunto ganador tiene **valores contradictorios** empates en `(authority_rank, published_date)` (ej. `14 días` vs `30 días`), devuelve `status="unresolved_conflict"` conservando **todos** los reclamos empatados y sus citas `[doc_id]` sin usar `similarity_score` como desempate ni promediar cantidades.

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_079_resolve_conflicting_documents/test_solution.py -v -m "not live"
```
