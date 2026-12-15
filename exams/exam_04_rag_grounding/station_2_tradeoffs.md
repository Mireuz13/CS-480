# Estación 2 — Decisión de Arquitectura y Trade-offs (15 min)

- **Prueba:** `exam_04_rag_grounding` (Semanas 4 + 5)
- **Escenario:** Asistente Corporativo de Cumplimiento y Contratos Multi-Tenant

## Restricciones Duras de Producción

Tu equipo diseña un asistente RAG para **200 clientes empresariales (`tenants`)** con un corpus total de **600,000 chunks** (`~3,000 chunks/tenant`):

- **Latencia máxima total (`p95 E2E`):** **`<= 1,100 ms`** por respuesta completa (presupuesto máximo de recuperación + reranking: **`<= 180 ms`**, quedando `~900 ms` para generación LLM y verificación).
- **Seguridad y fidelidad obligatorias:**
  1. Fuga cero entre tenants (`cross-tenant leakage == 0%`).
  2. Alucinación de cifras/cláusulas prohibida (**`< 0.5%`**), con **citas verificables por oración** exigidas por auditoría legal.
  3. El 35% de las consultas incluyen códigos internos raros (ej. `CLS-409B`, `ERR_KRONOS_91`); el 25% son preguntas generales fuera de contratos (ej. *"Redacta una disculpa formal cortés"* sin hechos contractuales).
  4. Existen conflictos frecuentes entre anexos vigentes (`authority_rank=1`, año 2025) y manuales wiki (`authority_rank=2`, más recientes o con alto solapamiento léxico), además de chunks largos repetidos.

## Preguntas de Diseño (15 min)

1. **Etapa 1 — Pre-filtering, Híbrido y HyDE:**
   - **(a)** Justifica si aplicas **pre-filtering** (índice particionado / máscara por `tenant` antes del `Top-K`) vs. post-filtering cuando cada tenant representa en promedio `0.5%` del corpus. Calcula la probabilidad esperada de resultados útiles en `Top-20` global con post-filtering si el vecino más ruidoso pertenece al 99.5% restante.
   - **(b)** ¿En qué subconjunto de consultas activarías **HyDE**, con qué peso `alpha` de ancla sobre la query original, y cómo combinas búsqueda densa con **BM25 + RRF** para que los códigos `CLS-409B` no mueran ante alucinaciones de HyDE?
2. **Etapa 2 — Cross-Encoder vs. ColBERT Late Interaction vs. Sin Reranker:**
   - **(c)** Evalúa los tres diseños bajo `p95 recuperación+rerank <= 180 ms` y costo de RAM sobre `600k` chunks (`L_d = 128` tokens):
     - Opción 1: Bi-encoder puro (`Top-5`) sin Etapa 2.
     - Opción 2: Etapa 1 Híbrida (`Top-100`) -> Cross-Encoder sobre los 100 (`4.5 ms/par` en GPU compartida) -> `Top-5`.
     - Opción 3: Etapa 1 Híbrida (`Top-30`) -> **Cross-Encoder** o **ColBERTv2 proyectado/cuantizado** -> `Top-6` ordenados en forma U (*Lost in the Middle*).
   - Selecciona la arquitectura óptima calculando el presupuesto aproximado en ms y RAM.
3. **Etapa 3 — Gate Self-RAG ($\delta$), Arbitraje y Tríada RAG:**
   - **(d)** ¿Qué umbral `delta` configuras en **modo legal factual** (Paper 03 §4.3 ALCE/citas obligatorias) vs. **modo asistente general** para las consultas tipo *"Redacta una disculpa"*? ¿Qué regla aplicas cuando dos políticas empatan en autoridad y fecha con cifras distintas (`14 días` vs `30 días`), y cómo evitas que `Overall = (CR + GR + AR)/3` apruebe un `GR = 0.0`?
