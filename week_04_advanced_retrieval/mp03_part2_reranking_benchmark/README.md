# MP3 Parte 2 (Proyecto 03): Reranking & Retrieval Benchmark

- **Semana:** `week_04_advanced_retrieval` (Semana 4: Búsqueda Semántica Avanzada y Late Interaction)
- **Alcance:** Cierre de Semana 4 integrando pre-filtering multi-tenant, fusión híbrida RRF, HyDE con ancla, reranking Etapa 2 (Cross-Encoder y ColBERT MaxSim) y evaluación cuantitativa rigurosa (`Recall@k`, `MRR@k`, `NDCG@k`).

## Arquitectura del Pipeline Multi-Etapa
```text
Query + MetadataFilter
  ├─► Pre-filter por tenant / domain / año  (Aislamiento estricto)
  ├─► (Opcional) HyDE query blending + re-normalización L2
  ├─► Etapa 1: Dense Cosine + Léxico BM25-like -> RRF Top-N
  └─► Etapa 2 (sobre presupuesto Top-N):
        ├─ "none"          -> ranking directo de Etapa 1
        ├─ "cross_encoder" -> sigmoide estable + mezcla calibrada
        └─ "colbert"       -> MaxSim token-a-token con máscara <pad>
  └─► Evaluador: Recall@k, MRR@k, NDCG@k (resistente a IDs duplicados)
```

## Etapas en [`starter.py`](./starter.py)
1. **Etapa 1 — Métricas IR sin trampas:** Implementa `recall_at_k`, `reciprocal_rank` y `ndcg_at_k` (`(2^rel - 1) / log2(rank + 1)`), deduplicando IDs repetidos para que ningún bug o duplicado pueda inflar métricas por encima de `1.0`.
2. **Etapa 2 — Pre-filtering y Recuperación Etapa 1 (RRF / HyDE):** Implementa `matches_filter`, `build_stage1_candidates`, la mezcla unitaria de HyDE (con fallback limpio ante borradores vacíos/nulos) y el recorte presupuestado a `stage1_top_n`.
3. **Etapa 3 — Rerankers de Etapa 2:** Implementa `stable_sigmoid`, el reranking por `CrossEncoderProtocol` respetando el presupuesto máximo de llamadas y `colbert_maxsim` ignorando tokens `<pad>`.
4. **Etapa 4 — Motor de Benchmark Comparativo:** Completa `run_query_pipeline`, `evaluate_pipeline` y `compare_pipelines` para demostrar cuantitativamente la mejora de Recall/MRR/NDCG frente a `dense_only`.

## Ejecución de pruebas
```bash
uv run pytest week_04_advanced_retrieval/mp03_part2_reranking_benchmark/ -v
```
