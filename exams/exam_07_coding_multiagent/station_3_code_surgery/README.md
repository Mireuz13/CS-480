# Estación 3 — Cirugía de Código: Safe Patch & Robust Multi-Agent Vote

> **Tiempo límite:** 15 minutos

## Objetivo
Repara los dos bugs críticos de producción en `starter.py` para superar `test_surgery.py`:
1. `apply_unique_patch(source: str, old_block: str, new_block: str) -> str`:
   - Reemplaza `old_block` por `new_block` **únicamente** si aparece exactamente **1 vez** en `source`.
   - Si `old_block` está vacío, ausente (`0` veces) o es ambiguo (`> 1` veces), lanza `PatchConflictError` sin mutar el código.
2. `robust_numeric_consensus(estimates: list[float]) -> float`:
   - Calcula la agregación numérica resistente a *outliers* bizantinos (usando mediana + rechazo MAD de extremos extremos y promediando los estimados válidos retenidos).
   - Lanza `ValueError` si la lista está vacía o no contiene números finitos.

## Verificación
```bash
uv run pytest exams/exam_07_coding_multiagent/station_3_code_surgery -v
CS480_TEST_SOLUTION=1 uv run pytest exams/exam_07_coding_multiagent/station_3_code_surgery -v
```
