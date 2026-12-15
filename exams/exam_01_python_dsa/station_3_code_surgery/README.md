# Estación 3 — Cirugía de Código (15 min)

- **Prueba:** `exam_01_python_dsa` (Módulos 0A + 0B)
- **Archivo a reparar:** [`starter.py`](./starter.py)
- **Suite de verificación:** [`test_surgery.py`](./test_surgery.py)

## Objetivo (En 2 líneas)
Reparar la función crítica `merge_overlapping_spans(spans)` en `starter.py` para compactar fragmentos de contexto solapados o contiguos por documento en $O(N \log N)$ sin pérdida de rango ni de relevancia máxima.

## Contexto del Incidente
Un pipeline RAG recupera múltiples ventanas `TextSpan(doc_id, start, end, score)` del mismo documento y las compacta antes de armar el prompt. La implementación actual en `starter.py` pasa pruebas básicas, pero en producción **fragmenta documentos intercalados, recorta spans anidados, pierde los scores más altos y entrega el contexto desordenado**.

## Contrato de `merge_overlapping_spans`

1. Acepta cualquier `Iterable[TextSpan]` (incluidos generadores de un solo uso) sin mutar colecciones del llamador.
2. Nunca mezcla spans con distinto `doc_id`.
3. Para un mismo `doc_id`, fusiona dos spans si se solapan o son contiguos en intervalos semiabiertos `[start, end)` (es decir, `next_span.start <= current.end`).
4. Al fusionar: `start = min(...)`, `end = max(...)`, `score = max(...)` (incluyendo scores negativos).
5. Retorna una nueva `list[TextSpan]` ordenada determinísticamente por `(-score, doc_id, start, end)`.

## Ejemplo Rápido

```text
Entrada:
  TextSpan("d1", 0, 20, 0.4), TextSpan("d2", 0, 5, 0.7), TextSpan("d1", 5, 12, 0.9), TextSpan("d1", 20, 25, 0.6)

Salida esperada:
  [
    TextSpan("d1", 0, 25, 0.9),   # [0,20) + [5,12) + [20,25) fusionados; preserva end=25 y score=0.9
    TextSpan("d2", 0, 5, 0.7),    # d2 permanece separado y ordenado después por menor score
  ]
```

## Cómo Probar tu Cirugía

```bash
uv run pytest exams/exam_01_python_dsa/station_3_code_surgery/test_surgery.py -v
```
