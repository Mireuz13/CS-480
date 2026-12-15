# Semana 4: Búsqueda Semántica Avanzada y Late Interaction (`week_04_advanced_retrieval`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_072_semantic_vs_lexical_search`](./ps_072_semantic_vs_lexical_search/) | `#72` | `implement` | `live` *(live+mock)* | `medium` | Search by Meaning, Not by Words (implement | live | medium) |
| [`ps_075_rewrite_query_before_search`](./ps_075_rewrite_query_before_search/) | `#75` | `implement` | `live` *(live+mock)* | `medium` | Rewrite the Query Before You Search (implement | live | medium) |
| [`ps_076_metadata_pre_filtering`](./ps_076_metadata_pre_filtering/) | `#76` | `implement` | `live` *(live+mock)* | `medium` | Filter by Metadata Before You Rank (implement | live | medium) |
| [`ps_037_rerank_retrieved_chunks`](./ps_037_rerank_retrieved_chunks/) | `#37` | `implement` | `live` *(live+mock)* | `medium` | Rerank the Retrieved Chunks (implement | live | medium) |
| [`ps_073_cross_encoder_reranking`](./ps_073_cross_encoder_reranking/) | `#73` | `implement` | `live` *(live+mock)* | `medium` | Rerank With a Model That Understands the Question (implement | live | medium) |
| [`ps_117_hyde_hypothetical_doc_search`](./ps_117_hyde_hypothetical_doc_search/) | `#117` | `implement` | `stdlib` | `medium` | Search With the Answer You Hope to Find *(HyDE)* (implement | stdlib | medium) |
| [`ps_122_colbert_late_interaction`](./ps_122_colbert_late_interaction/) | `#122` | `implement` | `stdlib` | `medium` | Late Interaction: Score Every Token *(ColBERT)* (implement | stdlib | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp03_part2_reranking_benchmark`](./mp03_part2_reranking_benchmark/) | **MP3 Parte 2 (Proyecto 03): Reranking & Retrieval Benchmark** | Cierre de reranking neural/cross-encoder y benchmarking riguroso de Recall@k y MRR. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_04_advanced_retrieval -m 'not live'
```
