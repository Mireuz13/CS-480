# Estación 1 — Autopsia de un Bug Silencioso (15 min)

- **Prueba:** `exam_04_rag_grounding` (Semanas 4 + 5)
- **Foco:** HyDE (normalización + fuga de borrador), pre-filtering multi-tenant, verificación oración-por-oración (`split_sentences` + IDs fantasma) y arbitraje de fechas con `None`.

## Contexto de Producción

El módulo de búsqueda y respuesta RAG siguiente corre en producción **sin lanzar excepciones** en pruebas locales con corpus público pequeño y preguntas de una sola oración sencilla. Al abrir tráfico multi-tenant real aparecen **cuatro fallos silenciosos**:

1. Clientes del tenant `"acme"` (que representan solo el `4%` del índice) reciben `"No hay evidencia"` en `80%` de las consultas pese a que sus documentos sí existen.
2. Cuando se activa HyDE para la consulta rara `"ERR_KRONOS_7"`, la respuesta cita **`[hypothetical_0]`** e inventa pasos TLS que no existen en ningún runbook real.
3. Una respuesta multi-oración sobre `"API v2.1"` devuelve `grounded=True`, pero la segunda oración afirma `"La cuota gratis es ilimitada"` sin ninguna fuente mientras `API v2.1` quedó partido erróneamente.
4. En arbitraje de políticas con fechas `date` mezcladas con `None`, o el sistema rompe con `TypeError` o elige un blog antiguo porque tuvo mayor similitud coseno.

```python
from __future__ import annotations

import math
import re
from typing import Any


def hyde_prefilter_and_verify(
    query: str,
    query_vec: list[float],
    hypo_text: str,
    hypo_vec: list[float],
    corpus: list[dict[str, Any]],
    tenant: str,
    llm_answer: str,
    top_k: int = 3,
) -> dict[str, Any]:
    # 1. HyDE blending + pool
    blended = [0.5 * q + 0.5 * h for q, h in zip(query_vec, hypo_vec, strict=True)]
    pool = list(corpus) + [{"doc_id": "hypothetical_0", "tenant": tenant, "vec": hypo_vec, "text": hypo_text}]

    # 2. Scoring y recorte top_k
    scored = sorted(pool, key=lambda d: sum(a * b for a, b in zip(blended, d["vec"], strict=True)), reverse=True)
    candidates = [d for d in scored[:top_k] if d["tenant"] == tenant]
    if not candidates:
        return {"abstained": True, "grounded": True, "hits": []}

    # 3. Verificación de citas
    valid_ids = {d["doc_id"] for d in candidates}
    sentences = [s.strip() for s in llm_answer.split(".") if s.strip()]
    cited_all = re.findall(r"\[([A-Za-z0-9_]+)\]", llm_answer)
    has_valid_cite = any(cid in valid_ids for cid in cited_all)
    grounded = bool(sentences) and has_valid_cite

    return {"abstained": False, "grounded": grounded, "hits": candidates, "sentences": sentences}
```

## Preguntas de Diagnóstico (15 min)

1. **HyDE (Fuga y Geometría):**
   - **(a)** Señala los **dos** errores críticos en las líneas de HyDE (`blended` y `pool`) y explica por qué provocan tanto desplazamiento de score frente a vectores largos como que el LLM cite `[hypothetical_0]`.
2. **Pre-filtering vs. Post-filtering (Traza numérica):**
   - **(b)** Con `corpus = [pub_1(score=0.92), pub_2(0.90), pub_3(0.89), acme_1(0.85), acme_2(0.80)]`, `top_k=3`, `hypo_vec` con score `0.88` para `"acme"`, muestra qué contiene exactamente `scored[:3]` y qué devuelve `candidates`. ¿Por qué el cliente `"acme"` sufre abstención falsa de `"No hay evidencia"`?
3. **Verificación de Citas y Segmentación:**
   - **(c)** Ejecuta mentalmente `sentences` y `grounded` sobre `llm_answer = "Según la API v2.1 el SLA es 4h [acme_1]. Además el soporte es gratis 24/7."` con `valid_ids = {"acme_1", "hypothetical_0"}`. ¿Qué lista produce `llm_answer.split(".")` y por qué `has_valid_cite = any(cid in valid_ids ...)` aprueba silenciosamente la alucinación de la segunda oración (y aceptaría `[acme_1, doc_999]`)?
4. **Corrección Arquitectónica:**
   - **(d)** Enumera los cambios mínimos obligatorios (en orden de ejecución) para que HyDE, aislamiento multi-tenant y verificación por oración con citas múltiples `[doc_1, doc_2]` queden blindados.
