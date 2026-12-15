# Estación 3 — Cirugía de Código: Gate de Regresión, Trazas y Ruta Sandboxed

> **Tiempo límite:** 15 minutos

## Objetivo
Repara los tres fallos silenciosos en `starter.py` para pasar `test_surgery.py`:
1. `validate_sandbox_target(workspace_root: Path, relative_arg: str) -> Path`:
   Rechaza rutas absolutas, traversals (`..`) y **symlinks dentro del workspace que apunten fuera de `workspace_root`**.
2. `detect_spin_loop(steps: list[tuple[str, str]]) -> bool`:
   Recibe tuplas `(tool_name, canonical_args)` consecutivas. Debe retornar `True` si los últimos 3 pasos tienen idéntico `(tool_name, canonical_args)`, y **NO** dar falso positivo cuando solo se repite el `tool_name` con distintos argumentos.
3. `regression_gate(baseline_pass: dict[str, bool], candidate_pass: dict[str, bool], critical_ids: set[str]) -> bool`:
   Retorna `False` si cae el pass rate global **o** si algún `case_id` en `critical_ids` pasa en baseline y falla en candidate (`PASS -> FAIL`), aunque el promedio total haya subido o empatado.

## Verificación
```bash
uv run pytest exams/exam_08_mcp_evals/station_3_code_surgery -v
CS480_TEST_SOLUTION=1 uv run pytest exams/exam_08_mcp_evals/station_3_code_surgery -v
```
