# Prueba Quincenal 3: Context Engineering y Retrieval

- **Momento de aplicación:** Al cierre de Semanas 2 + 3
- **Foco de evaluación:** Presupuesto de contexto, prompt caching, sesgo posicional (*Lost in the Middle*) y métricas de recuperación (BM25 + RRF).
- **Duración total:** 45 minutos (15 min por estación)

## Reglas del Sprint (45 min)

1. Trabaja las estaciones **en orden** con cronómetro de **15 minutos** por estación.
2. En las Estaciones 1 y 2, escribe tus respuestas antes de abrir [`solution_notes.md`](./solution_notes.md).
3. En la Estación 3, repara únicamente [`station_3_code_surgery/starter.py`](./station_3_code_surgery/starter.py) sin leer `solution.py` durante el intento, y valida con `pytest`.

## Estaciones
1. [`station_1_bug_autopsy.md`](./station_1_bug_autopsy.md) — Autopsia de un bug silencioso (15 min)
2. [`station_2_tradeoffs.md`](./station_2_tradeoffs.md) — Decisión de arquitectura y trade-offs (15 min)
3. [`station_3_code_surgery/`](./station_3_code_surgery/) — Cirugía de código verificada con `pytest` (15 min)

## Autoevaluación al Finalizar

- Estaciones 1 y 2: contrasta tus respuestas contra la guía y rúbrica en [`solution_notes.md`](./solution_notes.md).
- Estación 3: verifica tu cirugía sobre `starter.py` ejecutando:

```bash
uv run pytest exams/exam_03_context_retrieval/station_3_code_surgery/test_surgery.py -v
```
