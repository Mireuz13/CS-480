# Estación 1 — Autopsia de un Bug Silencioso (15 min)

- **Prueba:** `exam_03_context_retrieval` (Semanas 2 + 3)
- **Foco:** Arquitectura de prefijos para *KV/Prompt Caching*, atomicidad `assistant(tool_calls) -> tool` al recortar historial, fusión RRF por rangos y evaluación fiel de `Recall@k` por `doc_id`.

## Contexto de Producción

Un servicio RAG multi-turno prepara el payload de mensajes para el LLM fusionando resultados léxicos (`bm25_hits`) y vectoriales (`dense_hits`), y además reporta `Recall@k` sobre un conjunto de evaluación con *qrels* (`relevant_doc_ids`). El helper siguiente aprobó las pruebas unitarias simples (historial corto sin herramientas, 1 chunk único por documento) y **corre en Python sin lanzar jamás una excepción**.

Sin embargo, en producción y evaluación offline aparecen tres anomalías graves:
1. La factura de tokens *uncached* y el TTFT se dispararon al 100% — los dashboards muestran **0% de *KV-Cache Hit*** pese a que el `system_prompt` mide **4,500 tokens idénticos** entre todas las peticiones.
2. En sesiones largas con herramientas, el proveedor rechaza turnos con `400 Bad Request` alegando mensajes `role="tool"` sin llamada previa, y si algún endpoint desactiva el recorte pasando `max_history_msgs=0`, el consumo de tokens explota.
3. El tablero de evaluación offline presume **`Recall@3 = 1.50`**, pero al auditar manualmente los prompts inyectados, uno de los documentos clave jamás llega al contexto del modelo.

```python
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any


def prepare_rag_request(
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
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": f"[{now_iso}] {system_prompt}"}
    ]
    messages.extend(history[-max_history_msgs:])

    rrf_scores: dict[str, float] = defaultdict(float)
    chunk_by_id: dict[str, dict[str, Any]] = {}
    for hits in (bm25_hits, dense_hits):
        for rank, chunk in enumerate(hits):
            cid = chunk["chunk_id"]
            chunk_by_id[cid] = chunk
            rrf_scores[cid] += 1.0 / (60 + rank)

    top_ids = sorted(rrf_scores, key=lambda cid: rrf_scores[cid], reverse=True)[:k]
    top_chunks = [chunk_by_id[cid] for cid in top_ids]
    context = "\n\n".join(c["text"] for c in top_chunks)
    messages.append({"role": "user", "content": f"Contexto:\n{context}\n\nPregunta: {user_query}"})

    hits_count = sum(1 for c in top_chunks if c["doc_id"] in relevant_doc_ids)
    recall_at_k = hits_count / len(relevant_doc_ids) if relevant_doc_ids else 1.0
    return {"messages": messages, "top_chunks": top_chunks, "recall_at_k": recall_at_k}
```

## Preguntas de Diagnóstico (15 min)

1. **Causa raíz (KV-Cache + Atomicidad del historial):**
   - **(a)** ¿Por qué anteponer `[{now_iso}] ` al `system_prompt` destruye el *KV/Prompt Cache* del proveedor en producción (incluso en los 4,500 tokens posteriores que nunca cambian) sin lanzar ningún error?
   - **(b)** ¿Qué invariante de esquema conversacional rompe `history[-max_history_msgs:]` cuando hubo llamadas a herramientas, y qué bug silencioso ocurre en Python si un llamador pasa `max_history_msgs=0`?

2. **Traza numérica de falla silenciosa (Historial + RRF + `Recall@k > 1.0`):**
   Ejecutas `prepare_rag_request(..., max_history_msgs=4, k=3)` con:
   - `history = [u1, assistant(tool_calls=[tc1, tc2]), tool(tc1), tool(tc2), assistant_final, u2]`
   - `bm25_hits = [{"chunk_id": "d1#c0", "doc_id": "d1", ...}, {"chunk_id": "d1#c1", "doc_id": "d1", ...}, {"chunk_id": "d1#c2", "doc_id": "d1", ...}, {"chunk_id": "d2#c0", "doc_id": "d2", ...}]`
   - `dense_hits = [{"chunk_id": "d1#c1", "doc_id": "d1", ...}, {"chunk_id": "d1#c0", "doc_id": "d1", ...}, {"chunk_id": "d1#c2", "doc_id": "d1", ...}, {"chunk_id": "d2#c0", "doc_id": "d2", ...}]`
   - `relevant_doc_ids = {"d1", "d2"}`

   Traza paso a paso:
   - **(a)** Qué secuencia exacta de mensajes queda en `messages[1:-1]` y por qué el LLM la rechaza.
   - **(b)** Qué scores RRF calcula el bucle, qué `top_chunks` selecciona para `k=3`, qué `recall_at_k` devuelve (**y cuál es el `Recall@3` real**), y qué ocurre además si `"d1#c0"` aparece duplicado en `bm25_hits` o si una consulta llega con `relevant_doc_ids = set()`.

3. **Impacto del "hotfix" ingenuo:**
   Un compañero propone dos parches rápidos: (i) mover la fecha a un segundo mensaje `{"role": "system", "content": f"Fecha: {now_iso}"}` insertado justo **después** del `system_prompt` principal pero **antes** de `history`, y (ii) cambiar la penúltima línea a `recall_at_k = min(1.0, hits_count / len(relevant_doc_ids))`. Explica por qué el pipeline **sigue roto** identificando al menos **3 fallos que permanecen** (en caché multi-turno, en la cobertura real de documentos y en la fórmula/deduplicación RRF).

4. **Corrección estructural:**
   Describe la arquitectura corregida y escribe el núcleo de Python (~20–26 líneas clave) asegurando: (i) prefijo estático inmutable desde el token 0 (`system_prompt` -> `history` -> bloque dinámico final con `now_iso` + `context` + `user_query`), (ii) recorte atómico por grupos `[assistant(tool_calls) + sus tool results]` y manejo correcto de `max_history_msgs <= 0`, y (iii) RRF 1-based con deduplicación intra-lista de `chunk_id`, colapso por `doc_id` único al seleccionar `k` documentos y cálculo exacto de `Recall@k` $\in [0, 1]$ (sin devolver `1.0` falso cuando `relevant_doc_ids` está vacío).
