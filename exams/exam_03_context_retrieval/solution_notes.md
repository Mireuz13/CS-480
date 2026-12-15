# Notas de Solución y Rúbrica — Prueba Quincenal 3 (`exam_03_context_retrieval`)

> **Uso exclusivo posterior al intento cronometrado:** Revisa estas notas solo después de completar los 45 minutos de las Estaciones 1–3.

---

## Estación 1 — Autopsia Resuelta (`station_1_bug_autopsy.md`)

### 1. Causa raíz (KV-Cache + Atomicidad del historial)
- **(a) Destrucción del *KV/Prompt Cache* (`L33–L36`):**
  - El *prompt caching* de los proveedores LLM indexa los tensores Key-Value por **coincidencia exacta de prefijo desde el token 0**.
  - Al anteponer `[{now_iso}] ` (`%Y-%m-%dT%H:%M:%SZ`, granularidad de segundos) al inicio de `messages[0]["content"]` antes de los `4,500` tokens estáticos de `system_prompt`, el primer bloque de tokens cambia en cada segundo/turno. Esto invalida **todos** los tokens posteriores aunque sean idénticos, provocando **0% de *cache hits*** y cobrando el 100% de prefill *uncached* sin lanzar jamás un error.
- **(b) Ruptura de atomicidad y trampa `[-0:]` (`L37`):**
  - `history[-max_history_msgs:]` recorta por índice plano en lugar de agrupar unidades atómicas. En sesiones con herramientas, un mensaje `assistant` con `tool_calls` y sus mensajes consecutivos `role="tool"` forman una **transacción indivisible**: si el slice corta justo en medio, quedan mensajes `role="tool"` huérfanos sin `assistant` previo que declare su `tool_call_id`. Python retorna la lista normalmente, pero la API del LLM rechaza el payload con **`400 Bad Request`**.
  - Además, si alguien pasa `max_history_msgs=0`, en Python `history[-0:]` equivale a `history[0:]` (**devuelve el historial completo** sin recortar nada, disparando el consumo de tokens).

### 2. Traza numérica de falla silenciosa (Historial + RRF + `Recall@k > 1.0`)
- **(a) Secuencia en `messages[1:-1]` con `max_history_msgs=4`:**
  - `history` tiene 6 elementos: `[u1, assistant(tool_calls=[tc1, tc2]), tool(tc1), tool(tc2), assistant_final, u2]`.
  - `history[-4:]` produce **`[tool(tc1), tool(tc2), assistant_final, u2]`**.
  - `tool(tc1)` y `tool(tc2)` quedan huérfanos sin su `assistant(tool_calls=[tc1, tc2])` padre $\rightarrow$ error **`400 Bad Request`** en el proveedor.
- **(b) Traza RRF (`L39–L48`) y `Recall@3` (`L52–L53`):**
  - El bucle usa `enumerate(hits)` **0-based** (`rank = 0, 1, 2, 3`), por lo que suma `1 / (60 + rank)` en lugar de `1 / (60 + rank_1based)`:
    - `"d1#c0"`: `1/60 + 1/61 = 0.016667 + 0.016393 = 0.033060`
    - `"d1#c1"`: `1/61 + 1/60 = 0.016393 + 0.016667 = 0.033060`
    - `"d1#c2"`: `1/62 + 1/62 = 0.032258`
    - `"d2#c0"`: `1/63 + 1/63 = 0.031746`
  - Para `k=3`, `top_ids = ["d1#c0", "d1#c1", "d1#c2"]`. Todos pertenecen a `"d1"`; `"d2#c0"` queda en el 4.º puesto y **no entra al prompt**.
  - `hits_count = 3` (cuenta 3 chunks repetidos del mismo `doc_id="d1"`), por lo que la función devuelve **`recall_at_k = 3 / 2 = 1.50`** (`> 1.0` imposible!), mientras el **`Recall@3` real** por documento único es **`1 / 2 = 0.50`** (`{"d1"} & {"d1", "d2"}`).
  - **Casos extra:**
    - Si `"d1#c0"` aparece duplicado en `bm25_hits` (ej. posiciones 0 y 1), suma `1/60 + 1/61 + 1/61 ≈ 0.049454`, auto-inflando artificialmente su score RRF.
    - Si `relevant_doc_ids = set()` (consulta sin etiquetas gold), `L53` devuelve **`1.0` falso**, contaminando al alza los promedios de evaluación (debe excluirse o retornar `None` / lanzar `ValueError`, nunca `1.0`).

### 3. Impacto del "hotfix" ingenuo
Los dos parches dejan **al menos 4 fallos graves** en producción:
1. **Caché multi-turno sigue roto:** Aunque el `system_prompt` principal ahora cachea, insertar `{"role": "system", "content": f"Fecha: {now_iso}"}` **antes** de `history` invalida todo el prefijo de `history` en cada nuevo segundo/turno (rompiendo el *KV-Cache Hit* sobre miles de tokens de historial acumulado). La metadata dinámica siempre va al **final** (junto al turno actual del usuario).
2. **`Recall@3` sigue mintiendo (`min(1.0, ...)`):** En la traza anterior, `min(1.0, 3 / 2) = 1.00`, ocultando que `"d2"` **nunca entró en `top_chunks`** cuando el `Recall@3` real es **`0.50`**. El clamp maquilla el bug en lugar de deduplicar por `doc_id`.
3. **Siguen produciéndose `tool` huérfanos y explosión en `max_history_msgs=0`:** Ninguno de los dos parches corrige `history[-max_history_msgs:]`.
4. **Siguen rotos RRF 0-based, duplicados intra-lista y empates no deterministas:** `enumerate(hits)` sin `start=1`, falta de `seen_in_list`, sobrescritura ciega `chunk_by_id[cid] = chunk` y desempate dependiente del orden de inserción.

### 4. Corrección estructural (Núcleo de solución)
```python
def _trim_history_atomic(history: list[dict[str, Any]], max_msgs: int) -> list[dict[str, Any]]:
    if max_msgs <= 0:
        return []
    groups: list[list[dict[str, Any]]] = []
    i = 0
    while i < len(history):
        msg = history[i]
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            group = [msg]
            i += 1
            while i < len(history) and history[i].get("role") == "tool":
                group.append(history[i])
                i += 1
            groups.append(group)
        else:
            groups.append([msg])
            i += 1

    kept: list[dict[str, Any]] = []
    for group in reversed(groups):
        if len(kept) + len(group) > max_msgs:
            break
        kept = group + kept
    return kept


def prepare_rag_request_fixed(
    system_prompt: str,
    history: list[dict[str, Any]],
    bm25_hits: list[dict[str, Any]],
    dense_hits: list[dict[str, Any]],
    relevant_doc_ids: set[str],
    user_query: str,
    max_history_msgs: int = 4,
    k: int = 3,
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Prefijo 100% estático desde el token 0 -> historial append-only -> contexto/metadata al final
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    messages.extend(_trim_history_atomic(history, max_history_msgs))

    rrf_scores: dict[str, float] = defaultdict(float)
    chunk_by_id: dict[str, dict[str, Any]] = {}
    for hits in (bm25_hits, dense_hits):
        seen_cids: set[str] = set()
        for rank, chunk in enumerate(hits, start=1):
            cid = chunk["chunk_id"]
            if cid in seen_cids:
                continue
            seen_cids.add(cid)
            chunk_by_id.setdefault(cid, chunk)
            rrf_scores[cid] += 1.0 / (60 + rank)

    ranked_cids = sorted(
        rrf_scores,
        key=lambda cid: (-rrf_scores[cid], chunk_by_id[cid]["doc_id"], cid),
    )
    top_chunks: list[dict[str, Any]] = []
    seen_docs: set[str] = set()
    for cid in ranked_cids:
        chunk = chunk_by_id[cid]
        if chunk["doc_id"] in seen_docs:
            continue
        seen_docs.add(chunk["doc_id"])
        top_chunks.append(chunk)
        if len(top_chunks) == k:
            break

    context = "\n\n".join(c["text"] for c in top_chunks)
    messages.append(
        {"role": "user", "content": f"[{now_iso}]\nContexto:\n{context}\n\nPregunta: {user_query}"}
    )
    recall_at_k = (
        len(seen_docs & relevant_doc_ids) / len(relevant_doc_ids)
        if relevant_doc_ids
        else None
    )
    return {"messages": messages, "top_chunks": top_chunks, "recall_at_k": recall_at_k}
```

### Rúbrica Estación 1 (10 pts)
| Criterio | Puntos |
| :--- | :---: |
| Explica invalidación total de *KV-Cache* por prefijo dinámico y ruptura de atomicidad `assistant/tool` + `[-0:]` | 3 |
| Traza exacta de `messages[1:-1]`, cálculo RRF 0-based, `Recall@3 = 1.50` vs `0.50` real, duplicado y `relevant=set()` | 3 |
| Identifica fallos restantes tras el hotfix (`history` sin caché, clamp oculta omisión de `d2`, `tool` huérfanos, RRF) | 2 |
| Propone corrección estructural completa (prefijo estático, grupos atómicos, RRF 1-based con dedup `cid`/`doc_id`) | 2 |

---

## Estación 2 — Cálculos Cuantitativos y Matriz (`station_2_tradeoffs.md`)

### Cálculos de Referencia (Back-of-the-Envelope)

1. **Presupuesto de Ventana 8K (`8,192` tokens):**
   - Costo base no-RAG por turno: $1{,}600\text{ (system)} + 1{,}500\text{ (history)} + 200\text{ (query/meta)} + 1{,}092\text{ (reserva salida)} = \mathbf{4{,}392\text{ tokens}}$.
   - Margen disponible para evidencia RAG: $8{,}192 - 4{,}392 = \mathbf{3{,}800\text{ tokens}}$ ($\approx 25.3$ chunks de 150 tokens).
   - **Diseño A (sin RAG):** $3{,}300\text{ in} + 1{,}092\text{ reserva} = \mathbf{4{,}392\text{ tokens}} \le 8{,}192$ ✅.
   - **Diseño B (`Top-30` chunks = `4,500` tokens):** $4{,}392 + 4{,}500 = \mathbf{8{,}892\text{ tokens}} > 8{,}192$ ❌ (**excede por 700 tokens**; incluso recortando historial de `1,500` a `800` tokens pierde contexto conversacional y corre riesgo de cortar `tool_calls`).
   - **Diseño C (`Top-8` chunks = `1,200` tokens):** $4{,}392 + 1{,}200 = \mathbf{5{,}592\text{ tokens}} \le 8{,}192$ ✅ (**2,600 tokens** de colchón libre).

2. **Costo Mensual de Input Tokens (`3,000,000 req/mes`, `\$0.20/1M` uncached, `\$0.04/1M` cached):**
   - Prefijo estático `1,600` tokens cacheado: $3\text{M} \times 1{,}600 / 10^6 \times \$0.04 = \mathbf{\$192/\text{mes}}$.
   - **Diseño A (`1,600` cached + `1,700` uncached):** $\$192 + (3 \times 1{,}700 \times \$0.20) = \$192 + \$1{,}020 = \mathbf{\$1{,}212/\text{mes}}$ (sin contar cómputo GPU de entrenamiento LoRA diario).
   - **Diseño B (`1,600` cached + `6,200` uncached con 30 chunks, o `5,500` tras recortar 700t):**
     - Con historial intacto: $\$192 + (3 \times 6{,}200 \times \$0.20) = \$192 + \$3{,}720 = \mathbf{\$3{,}912/\text{mes}}$ (> \$2,500 ❌).
     - Recortando historial a 800t: $\$192 + (3 \times 5{,}500 \times \$0.20) = \$192 + \$3{,}300 = \mathbf{\$3{,}492/\text{mes}}$ (> \$2,500 ❌).
   - **Diseño C (`1,600` cached + `2,900` uncached con 8 chunks):**
     - $\$192 + (3 \times 2{,}900 \times \$0.20) = \$192 + \$1{,}740 = \mathbf{\$1{,}932/\text{mes}} \le \$2{,}500/\text{mes}$ ✅ (**22.7% de margen** bajo presupuesto).

3. **Latencia Retrieval + Rerank (`p95 < 120 ms`):**
   - **Diseño A:** `0 ms` (sin índice).
   - **Diseño B:** Híbrido + Cross-Encoder pesado sobre **100 pares** $\approx \mathbf{250\text{–}350\text{ ms}}$ p95 (> 120 ms ❌).
   - **Diseño C:** BM25 + HNSW delta en paralelo (~20–30 ms) + RRF en CPU (< 1 ms) + Cross-Encoder ligero solo sobre **Top-20** (~40–50 ms) = **~65–85 ms p95** (< 120 ms ✅).

4. **Fundamentos Empíricos (Paper 01 + Paper 02):**
   - **Paper 02 (*RAG*, §4.5 *Index hot-swapping*):** Reemplazar el índice no paramétrico actualiza el conocimiento de forma instantánea (`4%–12%` con índice desfasado $\rightarrow$ `68%–70%` al intercambiar el índice sin reentrenar), mientras que actualizar pesos por fine-tuning nocturno deja **24 horas de desfase** y no soporta trazabilidad/provenance ni códigos exactos igual de bien que BM25+HNSW.
   - **Paper 01 (*Lost in the Middle*, §2.3 y §5):** Con `20–30` documentos (`~4–6K` tokens), la exactitud cae en forma de `U` (`GPT-3.5-Turbo`: `75.8%` al inicio $\rightarrow$ `53.8%` en el medio, debajo del `56.1%` *closed-book*), y aumentar de `20` a `50` documentos apenas aporta `~1%–1.5%` de ganancia en NQ. Truncar a **`Top-8` únicos** y ordenar **`[1, 3, 5, 7, 8, 6, 4, 2]`** evita el valle muerto.

### Matriz Comparativa de los 3 Diseños

| Diseño | Qué gana | Qué sacrifica | Cuándo falla |
| :--- | :--- | :--- | :--- |
| **A (LoRA Nocturno Paramétrico)** | `0 ms` de retrieval; prompt mínimo (`3,300` in-tokens $\rightarrow$ **\$1,212/mes**); sin infraestructura FAISS/BM25. | **Frescura < 1 h imposible** (ventanas de 24 h sin actualizar); riesgo de *catastrophic forgetting*, sin *provenance* (`doc_id`) y menor precisión en códigos exactos/SKUs. | Falla en el **primer día** por obsolescencia ante el 2–3% de cambios intradía (SLA frescura < 1 h) y en consultas de entidades raras. |
| **B (RAG `Top-30` + Cross-Encoder `Top-100`)** | Máximo **Recall@30** en primera etapa y reranking profundo sobre 100 candidatos. | **Desborda 8K (`8,892 > 8,192`)**; costo **\$3,492–\$3,912/mes** (> \$2,500); latencia **~280 ms** (> 120 ms); **curva en `U`** de Paper 01 entierra chunks `#8–#22` en el valle. | Falla simultáneamente en **latencia (< 120 ms)**, **ventana 8K**, **costo (\$2,500/mes)** y precisión cuando la respuesta cae en el medio de los 30 chunks. |
| **C (Híbrido Delta + RRF + Rerank `Top-20` + `Top-8` Edge-Ordered)** | Cumple los **4 SLAs**: **~65–85 ms** p95, **5,592 tokens** ($\le 8,192$), **\$1,932/mes** ($\le \$2,500$), frescura **< 15 min** (*hot-swap* Paper 02) y protección anti-U (*edge ordering* Paper 01). | Mayor complejidad operativa (sincronizar índice delta + BM25, deduplicación por `doc_id`, compactación atómica) y techo de **Recall@8** menor ante síntesis de muchas fuentes. | Falla si una consulta exige **> 8 documentos independientes** simultáneos o si el segmento delta crece sin compactación periódica elevando p95 > 120 ms. |

### Recomendación Cuantitativa
Adoptar el **Diseño C** (**~65–85 ms p95**, **5,592 tokens/turno**, **\$1,932/mes**, frescura **< 15 min**). Para cubrir sus dos límites operativos se deben acoplar dos salvaguardas: (1) **compactación nocturna del índice delta HNSW** al segmento principal (junto con *circuit breaker* del reranker si p95 > 95 ms, degradando a RRF puro), y (2) **presupuesto elástico hasta 12 chunks (`1,800` tokens, ~\$2,292/mes)** activado solo cuando el score del reranker sea disperso/multi-entidad y el historial actual consuma `< 900` tokens, manteniendo siempre el *edge ordering* `[1, 3, ..., 4, 2]`.

### Rúbrica Estación 2 (10 pts)
| Criterio | Puntos |
| :--- | :---: |
| Cálculos exactos de ventana `8,192` (`4,392` base, `3,800` margen RAG, `8,892` en B vs `5,592` en C) | 2.5 |
| Cálculos exactos de costo mensual con *KV-Cache* (`$1,212` A, `$3,492–$3,912` B, `$1,932` C frente a `$2,500`) | 2.5 |
| Evaluación correcta de latencia `< 120 ms` y frescura *hot-swap* (Paper 02) frente a LoRA nocturno | 2.5 |
| Análisis de curva en `U` / saturación (Paper 01 en Diseño B) + recomendación con salvaguardas en C | 2.5 |

---

## Estación 3 — Nota de Verificación (`station_3_code_surgery/`)

El código defectuoso en [`starter.py`](./station_3_code_surgery/starter.py) falla en **7 de los 10 tests deterministas** de [`test_surgery.py`](./station_3_code_surgery/test_surgery.py) (aprobando únicamente los 3 *smoke tests*):
- No valida `token_budget < 0`, `rrf_k <= 0` ni `max_chunks_per_doc <= 0`.
- Suma `chunk.score` crudo en lugar de aplicar RRF 1-based `1.0 / (rrf_k + rank)` por posición.
- No deduplica `chunk_id` dentro de una misma lista, permitiendo auto-inflación de RRF.
- No limita `max_chunks_per_doc` por `doc_id` y usa `break` en lugar de `continue` al hallar un chunk que excede el presupuesto restante.
- Mantiene orden descendente directo en vez del patrón anti-*Lost in the Middle* (`selected[0::2] + selected[1::2][::-1]`) y omite desempate determinista `(-score, doc_id, chunk_id)`.

La solución de referencia en [`solution.py`](./station_3_code_surgery/solution.py) resuelve todos estos casos pasando **10/10** pruebas offline.
