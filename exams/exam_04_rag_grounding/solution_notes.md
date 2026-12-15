# Notas de Solución y Rúbrica — Prueba Quincenal 4 (`exam_04_rag_grounding`)

> **Uso exclusivo posterior al intento cronometrado:** Revisa estas notas solo después de completar los 45 minutos de las Estaciones 1–3.

---

## Estación 1 — Autopsia Resuelta (`station_1_bug_autopsy.md`)

### 1. HyDE: Fuga y Geometría
- **Sin re-normalización L2 (`blended`):** Sumar `0.5 * q_unit + 0.5 * h` sin validar que `h` no sea nulo ni re-normalizar al final produce un vector cuya norma depende del ángulo y de la magnitud cruda de `hypo_vec` (y si `h` no estaba normalizado, secuestra completamente el ángulo hacia `h`).
- **Fuga del borrador (`pool`):** Agregar `{"doc_id": "hypothetical_0", ...}` al pool de candidatos permite que el documento alucinado (que por construcción suele parecerse mucho a `blended`) compita con documentos reales, entre en `top_k` y engañe tanto al generador como al verificador para emitir `[hypothetical_0]`.

### 2. Traza numérica de Post-filtering (`corpus` + `hypo`)
- Con `top_k = 3`, `scored[:3]` contiene **`[pub_1(0.92), pub_2(0.90), hypothetical_0(0.88)]`** (`pub_3(0.89)` y `acme_1(0.85)`, `acme_2(0.80)` quedan fuera del corte).
- Tras filtrar `if d["tenant"] == "acme"`: si corregimos el leak de `hypothetical_0`, `scored[:3]` pasa a `[pub_1, pub_2, pub_3]` $\rightarrow$ `candidates = []` $\rightarrow$ **falsa abstención (`80%` fallos en `"acme"`)**. Con `hypothetical_0` inyectado, peor aún: `candidates = [hypothetical_0]` (el usuario recibe solo alucinación sintética).
- **Solución:** Filtrar `corpus` por `tenant` (y metadatos) **antes** de calcular/ordenar el `top_k`, y no incluir jamás el borrador HyDE en `pool`.

### 3. Verificación por oración y `split(".")`
- `llm_answer.split(".")` produce **`['Según la API v2', '1 el SLA es 4h [acme_1]', 'Además el soporte es gratis 24/7']`**, partiendo `v2.1` en dos falsas oraciones.
- `has_valid_cite = any(cid in valid_ids for cid in cited_all)` evalúa `True` por `[acme_1]` en la primera oración, aprobando silenciosamente la segunda oración sin cita alguna y sin verificar si hay IDs fantasma en `[acme_1, doc_999]` (además de que la regex `[A-Za-z0-9_]+` ignora comas en `[d1, d2]` y guiones/puntos en IDs).

### 4. Checklist de corrección en orden
1. Calcular `q_unit = l2_normalize(query_vec)` y `h_unit` (fallback a `q_unit` si no hay hipotéticos válidos), promediar y **re-normalizar L2**.
2. Pre-filtrar `corpus` por `tenant` (sin `hypothetical_0`) antes de ordenar y tomar `top_k`.
3. Segmentar oraciones protegiendo versiones/decimales/URLs/abreviaturas.
4. Exigir por cada oración factual: $\ge 1$ cita, **0** IDs fuera de `valid_ids` reales y soporte (*entailment*) contra la unión de los pasajes citados.

### Rúbrica Estación 1 (10 pts)
- 3 pts: Identificar re-normalización L2 + prohibición estricta de indexar/devolver `hypothetical_0`.
- 3 pts: Traza exacta `scored[:3]` y diagnóstico cuantitativo de post-filtering vacío.
- 2 pts: Demostrar ruptura de `v2.1` en `split(".")` y fuga de segunda oración sin cita por `any(...)`.
- 2 pts: Orden correcto de la tubería segura (`pre-filter -> hyde -> top_k -> split protegido -> cita + entailment`).

---

## Estación 2 — Matriz de Evaluación (`station_2_tradeoffs.md`)

1. **Pre-filtering vs. Post-filtering + HyDE + Híbrido:**
   - Si cada tenant es `0.5%` del corpus (`p = 0.005`), en un `Top-20` global **esperas solo `20 * 0.005 = 0.1` documentos del tenant** (casi siempre `0` hits cuando los chunks públicos/vecinos superan en coseno). **Pre-filtering** (partición o bitmap/índice por `tenant_id` antes del `Top-K`) es obligatorio tanto por Recall como por aislamiento (`0%` cross-tenant leakage).
   - **HyDE + RRF:** Activar HyDE condicionalmente (o con peso ancla `alpha >= 0.5`) combinado en **RRF con BM25** preserva códigos exactos (`CLS-409B`, `ERR_KRONOS_91`) incluso cuando el borrador HyDE alucina vocabulario genérico.
2. **Arquitectura Etapa 2 bajo `p95 <= 180 ms`:**
   - Opción 1 (`Bi-encoder puro`): falla en vocabulario ambiguo/negaciones y falsos amigos (`< 0.5%` alucinación inalcanzable).
   - Opción 2 (`Top-100 Cross-Encoder` a `4.5 ms/par` secuencial): `450 ms` viola el presupuesto de `180 ms` (salvo *batching* paralelo agresivo); además `100` chunks suelen traer redundancia.
   - **Opción 3 (Ganadora): Etapa 1 Híbrida Pre-filtrada (`Top-25..30`) + Cross-Encoder batcheado (`~40-80 ms`) + deduplicación por `doc_id` + orden U-shaped en `Top-6`** (o ColBERTv2 cuantizado `d=128, 2-bit` reduciendo `~384 GB` FP32 naive de `600k*128*768` a unos pocos GB si se escala el índice). Cabe holgadamente dentro de `180 ms` dejando `> 900 ms` para generación y verificación.
3. **Self-RAG Gate ($\delta$), Conflictos y Tríada:**
   - En consultas **legales con citas obligatorias**, usar **`delta = 0.0`** (recuperación obligatoria, idéntico al protocolo ALCE en Paper 03 §4.3); en consultas generales conversacionales no factuales (*"redacta una disculpa"*), un router/gate separado o `delta ≈ 0.2` evita sobre-abstención (`Retrieve=no`).
   - En conflictos de igual autoridad y fecha (`14` vs `30` días), **prohibido promediar o desempatar por similitud coseno**: exponer `unresolved_conflict` con ambas citas.
   - En Tríada RAG, sustituir `(CR+GR+AR)/3` por **veto duro en Groundedness** (`GR < 0.8 -> fail`) + media armónica entre `(GR, AR)` para que un `GR = 0.0` con `AR = 1.0` nunca apruebe silenciosamente.

### Rúbrica Estación 2 (10 pts)
- 3 pts: Cálculo/justificación de pre-filtering multi-tenant y HyDE anclado + BM25 RRF.
- 4 pts: Presupuesto temporal (`<= 180 ms`) y de memoria comparando Bi-encoder vs Cross-Encoder Top-25/30 vs Top-100 y ColBERT.
- 3 pts: Calibración `delta=0` legal vs chat (`Retrieve=no`), no-desempate por coseno en conflictos y veto gate en Tríada.

---

## Estación 3 — Solución de Referencia (`station_3_code_surgery/solution.py`)
1. **`build_hyde_vector`:** Normaliza L2 query y borradores válidos (saltando vacíos/norma cero, fallback limpio a `q_unit`), calcula centroide unitario, pondera con `query_weight` y **re-normaliza L2** el resultado final (manejando cancelación antipodal).
2. **`retrieve_for_tenant`:** Pre-filtra `corpus` por `tenant` **sin incorporar nunca `hypothetical_drafts`** y ordena por similitud coseno determinista (`(-cos, doc_id)`).
3. **`verify_citations_per_sentence`:** Segmenta protegiendo `v2.1`, decimales, abreviaturas y URLs; exige en **cada** oración al menos 1 cita y **0** IDs fuera de `retrieved_docs`, soportando `[d1, d2]` y `[d1][d2]`.
4. **`pick_authoritative_claim`:** Clave segura `(authority_rank, 1 if published_at is None else 0, -toordinal, doc_id)` que evita `TypeError` y jamás usa `similarity_scores` para desempatar empates reales (`tie_conflict`).
