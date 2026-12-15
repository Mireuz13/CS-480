# MP4A (Proyecto 11): Build a Grounded RAG System

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Alcance:** 26 pasos · ~3h · Integración completa de Semana 5: chunking con solapamiento, pre-filtering multi-tenant híbrido (RRF), ordenamiento *Lost-in-the-Middle*, gate adaptativo Self-RAG, arbitraje de conflictos, verificación de citas oración-por-oración y juez Tríada RAG sin referencia.

## Arquitectura Completa
```text
Query + tenant
  ├─► Gate Self-RAG: p(Retrieve=yes) <= delta (si no exige citas) -> Direct Generation
  └─► Retrieve=yes:
        ├─► Pre-filter tenant + Hybrid RRF (Dense + BM25) + Dedupe doc + U-order (Paper 01)
        ├─► Si retrieved == []: Abstención calibrada inmediata (sin inventar)
        ├─► Árbitro de fuentes (Autoridad > Recencia; nunca promediar empates)
        └─► Generador citado -> Verificador oración-por-oración (decimales/URLs + joint entailment)
              └─► Cita fantasma o fallo de soporte -> Bloqueo -> Abstención segura + Tríada RAG (CR/GR/AR)
```

## Etapas en [`starter.py`](./starter.py)
1. **Etapa 1 — Chunking con solapamiento:** `chunk_document_with_overlap` para no cortar entidades ni cifras críticas en fronteras.
2. **Etapa 2 — Pre-filtering Híbrido + Orden U-shaped:** `hybrid_prefilter_search` filtrando por `tenant` **antes** del RRF y colocando mejores chunks en extremos (`reorder_lost_in_middle`).
3. **Etapa 3 — Árbitro de Confianza y Gate Self-RAG:** `select_authoritative_sources` (autoridad ascendente, recencia descendente, `None` al final) y control de abstención.
4. **Etapa 4 — Verificación por Oración y Tríada RAG:** `verify_answer_sentences`, `evaluate_triad_metrics` y el orquestador final `run_grounded_rag`.

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/mp04a_grounded_rag_system/ -v -m "not live"
```
