# #105 — Make the Tool Safe to Call Twice *(Idempotencia — Modo Debug)*

- **Semana:** `week_08_tool_execution` (Semana 8: Concurrencia, Idempotencia y Workspace)
- **Modo:** `debug` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_idempotency_deduplication`](../lectures/session_03_idempotency_deduplication/slides_and_whiteboard.md)

## Diagnóstico del Bug Silencioso
En [`starter.py`](./starter.py), el ejecutor idempotente compila y pasa pruebas triviales de un único reintento con diccionario idéntico en orden exacto, pero contiene **4 fallos silenciosos críticos**:
1. **Hash sensible al orden de claves del dict (`str(arguments)`):** Enviar `{"charge_id": "C1", "amount": 500}` y luego reintentar con `{"amount": 500, "charge_id": "C1"}` produce hashes distintos y **ejecuta el efecto secundario dos veces**!
2. **Silencio ante reutilización fraudulenta o errónea de clave (`IdempotencyConflictError`):** Si alguien reenvía `key="idem-42"` con `amount=900` distinto al `500` original, devuelve silenciosamente el resultado viejo de `500` en lugar de rechazar el conflicto.
3. **Condición de carrera bajo llamadas concurrentes:** Sin sincronización `threading.Lock`, dos hilos con la misma `idempotency_key` leen caché vacía al tiempo y cobran doble.
4. **Envenenamiento de clave ante fallo transitorio:** Si el handler falla en el intento 1, la clave queda bloqueada o corrompida impidiendo recuperarse en un reintento válido.

## Ejecución de pruebas
```bash
uv run pytest week_08_tool_execution/ps_105_idempotent_tool_execution/test_solution.py -v
```
