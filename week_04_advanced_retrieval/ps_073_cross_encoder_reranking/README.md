# `#73` — Rerank With a Model That Understands the Question (`ps_073_cross_encoder_reranking`)

- **Semana:** `week_04_advanced_retrieval` · **Modo:** `implement` · **Stack:** `live` *(live+mock)* · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Implementar un reranker tipo **Cross-Encoder** con procesamiento por lotes (*batching*), calibración sigmoide de logits y fusión lineal ponderada con el score de primera etapa (`alpha * ce + (1 - alpha) * retrieval`).

## ¿Qué se rompe en producción sin esto?
Un bi-encoder comprime pregunta y documento en vectores separados sin atención cruzada: confunde `"cómo cancelar una suscripción"` con `"cómo activar una suscripción"` porque comparten casi todas las palabras. Un **Cross-Encoder** lee `(query, doc)` juntos en el mismo contexto y separa relevancia real de falsos amigos léxicos.

```text
  Bi-Encoder:  emb(Q) · emb(D)   ──► O(1) por doc, ciego a negaciones cruzadas
  Cross-Encoder: CE([CLS] Q [SEP] D) ──► atención completa Q <-> D ──► sigmoid(logit)
```

## Contrato de Funciones (`starter.py`)
- `CrossEncoderCandidate` (`dataclass`): `doc_id`, `text`, `first_stage_score`.
- `CrossEncoderResult` (`dataclass`): `doc_id`, `text`, `first_stage_score`, `raw_logit`, `calibrated_prob`, `blended_score`, `rank`.
- `CrossEncoderModelProtocol` (`Protocol`): `predict(pairs: Sequence[tuple[str, str]]) -> Sequence[float]`.
- `sigmoid(logit: float) -> float`
- `cross_encoder_rerank(query, candidates, model, *, top_k=5, batch_size=8, alpha=0.8, min_prob=0.0) -> list[CrossEncoderResult]`

## Casos Borde que tu Código Debe Resistir
- Logits extremos (`+1000.0`, `-1000.0`) en `sigmoid` sin `OverflowError`.
- `batch_size <= 0`, `alpha` fuera de `[0.0, 1.0]` o `min_prob` fuera de `[0.0, 1.0]` -> `ValueError`.
- Umbral `min_prob` que filtra todos los candidatos irrelevantes devolviendo `[]`.

## Cómo Probar tu Solución

```bash
uv run pytest week_04_advanced_retrieval/ps_073_cross_encoder_reranking/test_solution.py -v -m "not live"
CS480_TEST_SOLUTION=1 uv run pytest week_04_advanced_retrieval/ps_073_cross_encoder_reranking/test_solution.py -v -m "not live"
```
