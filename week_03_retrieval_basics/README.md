# Semana 3: Retrieval Clásico, Híbrido y Reranking (`week_03_retrieval_basics`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_004_calculate_embedding_similarity`](./ps_004_calculate_embedding_similarity/) | `#04` | `implement` | `numpy` | `easy` | Calculate Embedding Similarity (implement | numpy | easy) |
| [`ps_005_top_k_semantic_search`](./ps_005_top_k_semantic_search/) | `#05` | `implement` | `numpy` | `easy` | Build Top-K Semantic Search (implement | numpy | easy) |
| [`ps_006_generate_hf_embeddings`](./ps_006_generate_hf_embeddings/) | `#06` | `implement` | `pytorch` | `medium` | Generate Embeddings with Hugging Face (implement | pytorch | medium) |
| [`ps_007_build_document_chunker`](./ps_007_build_document_chunker/) | `#07` | `implement` | `stdlib` | `easy` | Build a Document Chunker (implement | stdlib | easy) |
| [`ps_112_chunk_provenance_metadata`](./ps_112_chunk_provenance_metadata/) | `#112` | `implement` | `stdlib` | `medium` | Tell Each Chunk Where It Came From (implement | stdlib | medium) |
| [`ps_040_build_bm25_from_scratch`](./ps_040_build_bm25_from_scratch/) | `#40` | `implement` | `stdlib` | `medium` | Build BM25 From Scratch (implement | stdlib | medium) |
| [`ps_047_fuse_bm25_dense_rrf`](./ps_047_fuse_bm25_dense_rrf/) | `#47` | `implement` | `stdlib` | `medium` | Fuse BM25 and Dense Search With RRF (implement | stdlib | medium) |
| [`ps_024_measure_recall_and_mrr`](./ps_024_measure_recall_and_mrr/) | `#24` | `implement` | `numpy` | `medium` | Measure Retrieval with Recall@k and MRR (implement | numpy | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp03_part1_hybrid_catalog_search`](./mp03_part1_hybrid_catalog_search/) | **MP3 Parte 1 (Proyecto 03): Search the Problem Catalog** | 22 pasos · ~2h · Índice BM25 + índice denso + fusión híbrida RRF. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_03_retrieval_basics -m 'not live'
```
