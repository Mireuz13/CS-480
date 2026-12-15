# Estación 3 — Cirugía de Código (15 min)

- **Prueba:** `exam_04_rag_grounding` (Semanas 4 + 5)

## Instrucciones
[`starter.py`](./starter.py) implementa un servicio RAG con HyDE, pre-filtering por tenant, arbitraje de políticas y verificación de citas por oración. Actualmente **compila y corre sin sintaxis rota**, pero oculta **4 bugs silenciosos** que hacen fallar [`test_surgery.py`](./test_surgery.py):

1. **HyDE sin re-normalización L2 + fuga del borrador:** El vector HyDE mezcla query e hipotético sin normalizar L2, cae cuando el borrador es vacío, e inserta `"hypothetical_0"` dentro de los hits devueltos al modelo.
2. **Post-filtering por tenant + falta de orden U-shaped:** Recorta `top_k` antes de filtrar `doc.tenant == tenant`.
3. **Verificador de citas por oración roto:** Parte oraciones con `.split(".")` (rompiendo `v2.1` o decimales `99.5`) y aprueba la respuesta si *alguna* cita global es válida en lugar de exigir soporte y citas válidas en **cada** oración factual (y capturar IDs agrupados `[d1, d2]` o fantasma).
4. **Arbitraje de conflictos roto:** Falla con `TypeError` al mezclar `published_at=None` con `date`, y ante empates/conflictos ignora autoridad/recencia o rompe empates usando `similarity_score`.

Corrige únicamente [`starter.py`](./starter.py) hasta pasar el 100% de las pruebas.

```bash
uv run pytest exams/exam_04_rag_grounding/station_3_code_surgery/test_surgery.py -v
```
