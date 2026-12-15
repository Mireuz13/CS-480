# MP3 Parte 1 (Proyecto 03): Search the Problem Catalog (`mp03_part1_hybrid_catalog_search`)

- **Semana:** `week_03_retrieval_basics` (Semana 3: Retrieval Clásico, Híbrido y Reranking)
- **Alcance:** 22 pasos · ~2h · Chunker con *provenance*, índice BM25 desde cero, índice denso vectorizado en NumPy, fusión híbrida con Reciprocal Rank Fusion (RRF), *hot-swapping* de índice (Paper 02: RAG) y evaluación científica con `Recall@k` y `MRR`.

## Objetivo (En 2 líneas)
Construir `HybridCatalogSearch`, un motor de búsqueda híbrido desacoplado de SDKs externos (`Embedder`) que fragmenta documentos preservando trazabilidad exacta (`raw[char_start:char_end]`), combina búsqueda léxica (BM25) y semántica (coseno L2 en NumPy) mediante RRF deduplicado por `doc_id`, soporta *hot-swapping* atómico del índice y demuestra con `Recall@k` + `MRR` que lo híbrido supera a cada rama por separado.

## ¿Qué se rompe en producción sin esto?
Un pipeline RAG ingenuo (`text.split()` + `docs @ query` + "probé 3 preguntas a mano") colapsa en producción por cinco fallas silenciosas:
1. **Corte ciego sin *provenance*:** Partir cada 400 chars mutila cláusulas/código y `raw.find(chunk)` apunta a la sección equivocada cuando hay párrafos repetidos.
2. **Solo búsqueda densa:** Falla en códigos exactos (`ERR_QUOTA_429`, `RFC-9110`, `ps_040`); tal como demostró el **Paper 02 (RAG, Lewis et al. 2020)** en FEVER, los claims centrados en entidades requieren señales léxicas tipo BM25.
3. **Solo BM25 / suma cruda de scores:** BM25 no entiende sinónimos semánticos, y sumar `bm25 (18.4) + cosine (0.91)` deja que la escala sin acotar de BM25 aplaste a la rama vectorial.
4. **Chunks repetidos y vectores nulos:** Múltiples chunks del mismo `doc_id` inflan RRF y expulsan otros documentos del Top-K; un vector `[0, 0, ...]` produce `0/0 = NaN` rompiendo `argsort`.
5. **Conocimiento congelado o métricas ciegas:** Reiniciar el servidor para actualizar el catálogo viola el principio de memoria no paramétrica intercambiable (*index hot-swapping*, Paper 02 §4.5), y optimizar sin `Recall@k` + `MRR` oculta evidencia enterrada al final del contexto (*Lost in the Middle*, Paper 01).

## Arquitectura de `HybridCatalogSearch`

```text
  CatalogEntry(doc_id, title, content)
        │
        ▼  [Etapa 1] chunk_entry() / chunk_catalog()
  IndexedChunk(chunk_id="doc#c0", doc_id, char_start, char_end, section, text)
        │      Invariante: entry.content[char_start:char_end] == chunk.text
        ├───────────────────────────────┬───────────────────────────────┐
        ▼                               ▼                               │
  [Etapa 2] BM25Index             [Etapa 3] DenseVectorIndex            │
  (TF saturada + norm dl/avgdl    (Embedder Protocol + L2 Norm          │
   + IDF suavizado > 0)            + coseno seguro sin NaN)             │
        │                               │                               │
        │ ranks léxicos                 │ ranks semánticos              │
        └──────────────┬────────────────┘                               │
                       ▼                                                │
           [Etapa 4] reciprocal_rank_fusion()                           │
           (1 / (k + rank), dedup por doc_id)  ◄── swap_index() atómico ┘
                       │                           (Paper 02 Hot-Swap)
                       ▼
           [Etapa 5] evaluate() / benchmark()
           (Recall@k + MRR sobre Qrels: BM25 vs Dense vs Hybrid RRF)
```

---

## Ruta Incremental por Etapas (22 Pasos · ~2h)

Los contratos de datos inmutables (`CatalogEntry`, `IndexedChunk`, `SearchHit`, `EvalMetrics`) y el protocolo `Embedder` ya están definidos en [`starter.py`](./starter.py). Implementa etapa por etapa en orden:

### Etapa 1 (Pasos 1–5 · ~20 min): Chunker con Provenance e Invariante `raw[start:end]`
1. Revisa los contratos `@dataclass(frozen=True, slots=True)` en `starter.py` y las validaciones de invariantes (`len(text) == char_end - char_start`, `rank >= 1`, `k >= 1`).
2. Implementa el rastreo de encabezados Markdown (`#` a `######`), ignorando líneas `# comentario` dentro de bloques cercados ```` ``` ````, para determinar la `section` activa al inicio de cada chunk.
3. Implementa `chunk_entry(entry, *, chunk_size=400, overlap=80)`: valida `chunk_size > 0` y `0 <= overlap < chunk_size`, devolviendo `[]` si `entry.content` está vacío o es solo espacios.
4. Corta respetando fronteras seguras (`\n\n` > fin de oración > `\n` > espacio) sin partir palabras cuando existan fronteras en la ventana, haciendo *fallback* limpio al corte duro para tokens/URLs más largos que `chunk_size` (garantizando progreso estricto del cursor).
5. Implementa `chunk_catalog(entries, ...)` validando que no existan `doc_id` duplicados y manteniendo `entry.content[c.char_start:c.char_end] == c.text` en todos los `IndexedChunk`.

### Etapa 2 (Pasos 6–9 · ~25 min): Índice BM25 Desde Cero (`BM25Index`)
6. Implementa `tokenize(text)` en minúsculas extrayendo tokens alfanuméricos Unicode con guiones bajos (`re.findall(r"\w+", text.lower())`) para preservar identificadores exactos (`ERR_AUTH_409`, `ps_040`) y dividir palabras con guion (`RAG-Sequence` -> `["rag", "sequence"]`).
7. Calcula `idf(term)` con la fórmula suavizada estable $\ln\!\left(1 + \frac{N - df(t) + 0.5}{df(t) + 0.5}\right)$, garantizando `idf > 0` incluso cuando un término aparece en más del 50% de los chunks.
8. Implementa `score_all(query)` con saturación TF ($k_1$) y normalización por longitud ($b \cdot dl / \text{avgdl}$), devolviendo `0.0` sin dividir por cero si el corpus, el chunk o `avgdl` están vacíos.
9. Implementa `BM25Index.search(query, *, top_k=5, deduplicate=True)`: filtra `score > 0.0`, ordena deterministamente por `(-score, chunk_id)`, deduplica opcionalmente por `doc_id` conservando el mejor chunk y asigna `rank` 1-based.

### Etapa 3 (Pasos 10–13 · ~25 min): Índice Denso Vectorizado en NumPy (`DenseVectorIndex`)
10. Implementa `l2_normalize(vectors)` soportando vectores 1D `(D,)` y matrices 2D `(N, D)` con `np.float64`: valida finitud (lanza `ValueError` ante `NaN`/`inf`) y deja filas de norma cero en `0.0` sin producir `NaN` ni `RuntimeWarning`.
11. Implementa `DenseVectorIndex.__init__(chunks, embedder)`: codifica `[c.text for c in chunks]` vía `embedder.embed_texts(...)` (sin invocar al embedder si `chunks` está vacío), valida forma `(N, D)` y almacena la matriz normalizada L2.
12. Implementa `score_all(query)` invocando `embedder.embed_query(query)`, validando dimensión `(D,)` (o `(1, D)`), normalizando L2 y calculando similitud coseno vectorizada (`matrix @ q_norm`, acotada a `[-1.0, 1.0]`).
13. Implementa `DenseVectorIndex.search(query, *, top_k=5, deduplicate=True)` con desempate determinista `(-score, chunk_id)` y retorno limpio `[]` ante corpus vacío, query vacía o `top_k <= 0`.

### Etapa 4 (Pasos 14–18 · ~25 min): Fusión Híbrida RRF, Deduplicación y Hot-Swapping
14. Implementa `reciprocal_rank_fusion(rankings, *, k=60, top_k=None, deduplicate=True)` usando $\text{RRF}(d) = \sum_r \frac{1}{k + \text{rank}_r(d)}$ con rango **1-based**, conservando documentos que solo aparezcan en una de las listas y ordenando deterministamente por `(-rrf_score, doc_id)`.
15. Garantiza que cuando `deduplicate=True`, cada lista de entrada se colapse primero por `doc_id` (tomando su mejor chunk y evitando que un documento con 4 chunks sume $1/(k+1) + 1/(k+2) + \dots$) antes de fusionar, conservando el `SearchHit` representante más fuerte y registrando `bm25_rank` / `dense_rank` cuando corresponda.
16. Implementa `HybridCatalogSearch.swap_index(entries, *, version=None)` inspirado en el **Paper 02 (RAG §4.5)**: construye y valida el nuevo snapshot completo (chunks + BM25 + Dense) **antes** de reemplazar el estado activo, logrando *hot-swapping* atómico sin reiniciar el cliente ni corromper el índice previo si falla la validación o el embedder.
17. Implementa las propiedades (`index_version`, `swap_count`, `chunks`, `num_docs`, `num_chunks`) y los métodos `search_bm25(...)` y `search_dense(...)` leyendo el snapshot activo de forma segura.
18. Implementa `HybridCatalogSearch.search(query, *, top_k=5, rrf_k=None, candidate_k=None)` recuperando un *pool* amplio de candidatos únicos por `doc_id` en ambas ramas antes de fusionar con RRF y recortar `[:top_k]`.

### Etapa 5 (Pasos 19–22 · ~25 min): Evaluación Científica (`Recall@k`, `MRR`) y Ablation Benchmark
19. Implementa `deduplicate_doc_ids(doc_ids)` preservando el orden original.
20. Implementa `compute_recall_at_k(retrieved_doc_ids, relevant_doc_ids, k)` y `compute_reciprocal_rank(retrieved_doc_ids, relevant_doc_ids, k)` deduplicando **antes** de cortar `[:k]`, deteniendo `RR` en el primer relevante (`<= 1.0`) y devolviendo `0.0` seguro si `k <= 0` o `relevant_doc_ids` está vacío.
21. Implementa `evaluate_retrieval(eval_cases, search_fn, *, k=5)` excluyendo del promedio las queries con `relevant_doc_ids` vacío (registrándolas en `skipped_queries`) para jamás contaminar con `NaN` o `1.0` artificial.
22. Implementa `HybridCatalogSearch.evaluate(...)` y `HybridCatalogSearch.benchmark(...)` comparando `"bm25"`, `"dense"` y `"hybrid"` sobre el mismo dataset para demostrar cuantitativamente que la fusión RRF supera a ambos recuperadores individuales.

---

## Casos Borde Críticos que tu Código Debe Resistir
- **Invariante de *provenance*:** `entry.content[chunk.char_start:chunk.char_end] == chunk.text` incluso con encabezados `#`, bloques de código y espacios iniciales/finales.
- **URL o token más largo que `chunk_size`:** No puede generar chunks vacíos ni bucles infinitos (`cursor` siempre avanza).
- **Vector de norma cero `[0.0, 0.0, 0.0]`:** `l2_normalize` y `DenseVectorIndex` deben devolver similitud `0.0` sin `NaN` ni `RuntimeWarning`.
- **Anti-spam en BM25 y en RRF:** Saturación TF frena repeticiones excesivas en BM25, y la deduplicación por `doc_id` impide que 4 chunks de un mismo documento se auto-inflen o expulsen a otros documentos del Top-K.
- **Rollback atómico en *hot-swap*:** Un fallo del `Embedder` o `doc_id` duplicado durante `swap_index(...)` debe preservar intacto el índice anterior (`v1` sigue respondiendo).

## Cómo Probar tu Solución

```bash
# Ejecutar toda la suite determinista offline sobre tu starter.py:
uv run pytest week_03_retrieval_basics/mp03_part1_hybrid_catalog_search/ -v -m "not live"

# Auditar el estado completo con Ruff y Mypy:
uv run ruff check week_03_retrieval_basics/mp03_part1_hybrid_catalog_search/
uv run mypy week_03_retrieval_basics/mp03_part1_hybrid_catalog_search/starter.py
```
