# Estación 3 — Cirugía de Código: TIES Merge, GRPO Seguro y Fencing Token

> **Tiempo límite:** 15 minutos

## Objetivo
Repara los tres fallos silenciosos en `starter.py` para pasar `test_surgery.py`:
1. `ties_merge_lora_pair(base_w, a1, b1, alpha1, a2, b2, alpha2, *, keep_ratio=0.5) -> np.ndarray`:
   Reconstruye **primero** $\Delta W_k = \frac{\alpha_k}{r_k} B_k A_k$ (evitando términos cruzados $B_1 A_2$) y aplica TIES completo (**Trim -> Elect Sign -> Disjoint Mean**).
2. `safe_group_advantages(rewards: list[float]) -> list[float]`:
   Normaliza `(r - mean) / std` devolviendo `[0.0, ...]` cuando todas las recompensas del grupo son iguales (varianza cero -> sin `ZeroDivisionError` ni explosión numérica!).
3. `FencedLedger.commit(fencing_token: int, key: str, value: str) -> None`:
   Rechaza escrituras de líderes zombie con `fencing_token < max_seen_token` lanzando `StaleTokenError`.

## Verificación
```bash
uv run pytest exams/exam_09_prod_posttraining/station_3_code_surgery -v
CS480_TEST_SOLUTION=1 uv run pytest exams/exam_09_prod_posttraining/station_3_code_surgery -v
```
