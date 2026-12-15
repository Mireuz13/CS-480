# Estación 3 — Cirugía de Código (15 min)

- **Prueba:** `exam_06_loops_concurrency` (Semanas 8 + 9)

## Instrucciones
[`starter.py`](./starter.py) contiene un mini-runtime agéntico que combina las 4 piezas críticas de Semanas 8 y 9: confinamiento de rutas, idempotencia de herramientas, freno pre-flight de dólares y checkpointer de conversación con reducer acumulativo. Corre sin errores de sintaxis, pero falla las 4 pruebas en [`test_surgery.py`](./test_surgery.py):

1. **Escape de workspace por symlink o prefijo hermano:** Usa comparación de strings `.startswith(...)` sin `.resolve()` + `.is_relative_to()`.
2. **Idempotencia frágil y sin conflicto:** Usa `str(args)` sensible al orden de claves del diccionario y no lanza `ValueError` cuando se reutiliza una clave con argumentos distintos.
3. **Presupuesto de dólares comprobado tarde (post-llamada) + olvido de tokens cacheados:** No detiene *pre-flight* cuando `spent + est_next > max_budget`, permitiendo superar `max_budget`.
4. **State graph amnésico:** Ignora `thread_id` al cargar/guardar snapshots en `checkpointer` y pisa `messages` en lugar de usar un reducer acumulativo `add_messages`.

Corrige únicamente [`starter.py`](./starter.py) hasta que pase todas las pruebas.

```bash
uv run pytest exams/exam_06_loops_concurrency/station_3_code_surgery/test_surgery.py -v
```
