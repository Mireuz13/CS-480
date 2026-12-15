# Semana 5: RAG Base, Grounding y Abstención (`week_05_rag_grounding`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_008_build_first_rag_pipeline`](./ps_008_build_first_rag_pipeline/) | `#08` | `agent loop` | `agent` | `medium` | Build Your First RAG Pipeline (agent loop | agent | medium) |
| [`ps_053_answer_with_citations_or_abstain`](./ps_053_answer_with_citations_or_abstain/) | `#53` | `implement` | `live` *(live+mock)* | `medium` | Answer With Citations, or Say You Can't (implement | live | medium) |
| [`ps_074_verify_sentence_citations`](./ps_074_verify_sentence_citations/) | `#74` | `implement` | `live` *(live+mock)* | `medium` | Check Every Sentence Has a Source (implement | live | medium) |
| [`ps_026_admit_unknown_abstention`](./ps_026_admit_unknown_abstention/) | `#26` | `implement` | `live` *(live+mock)* | `hard` | Make the Model Admit It Doesn't Know (implement | live | hard) |
| [`ps_080_adaptive_retrieval_gating`](./ps_080_adaptive_retrieval_gating/) | `#80` | `implement` | `live` *(live+mock)* | `medium` | Know When Not to Retrieve (implement | live | medium) |
| [`ps_079_resolve_conflicting_documents`](./ps_079_resolve_conflicting_documents/) | `#79` | `implement` | `live` *(live+mock)* | `medium` | Decide When Two Documents Disagree (implement | live | medium) |
| [`ps_009_fix_broken_rag_system`](./ps_009_fix_broken_rag_system/) | `#09` | `debug` | `pytorch` | `hard` | Fix a Broken RAG System (debug | pytorch | hard) |
| [`ps_126_reference_free_rag_judge`](./ps_126_reference_free_rag_judge/) | `#126` | `implement` | `stdlib` | `medium` | Judge a RAG Answer Without an Answer Key (implement | stdlib | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp04a_grounded_rag_system`](./mp04a_grounded_rag_system/) | **MP4A (Proyecto 11): Build a Grounded RAG System** | 26 pasos · ~3h · Chunking, búsqueda híbrida, citas verificables, abstención y verificación por oración. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_05_rag_grounding -m 'not live'
```
