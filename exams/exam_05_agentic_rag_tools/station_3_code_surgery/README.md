# Estación 3 — Cirugía de Código (15 min)

- **Prueba:** `exam_05_agentic_rag_tools` (Semanas 6 + 7)

## Instrucciones
[`starter.py`](./starter.py) implementa un pequeño motor integrado de **RAG agéntico + despachador de herramientas**. Compila sin errores, pero contiene **4 bugs silenciosos** que hacen fallar [`test_surgery.py`](./test_surgery.py):

1. **Filtro del modelo sin validar + secuestro de `tenant`:** `validate_search_filter` acepta campos desconocidos y deja que `raw_filter["tenant"]` sobrescriba a `session_tenant`.
2. **CRAG `incorrect` no purga pasajes locales:** Cuando los pasajes locales tienen puntuación `< lower_threshold`, el controlador conserva los pasajes locales obsoletos mezclados con los externos.
3. **Filtrado dinámico de tools aplica Top-K ANTES de RBAC:** Herramientas privilegiadas de `admin` ocupan los cupos del presupuesto y dejan sin herramientas al usuario `readonly`.
4. **Aduana de tool calling acepta `bool` como `int`, descarta claves extra en silencio y filtra secretos en errores:** `dispatch_tool_call` convierte silenciosamente `extra_typo`, permite `True` como entero, no genera esquema con `additionalProperties=False` y deja pasar DSNs / rutas en errores marcando `PermissionError` como `retryable=True`.

Repara únicamente [`starter.py`](./starter.py) hasta dejar todas las pruebas en verde.

```bash
uv run pytest exams/exam_05_agentic_rag_tools/station_3_code_surgery/test_surgery.py -v
```
