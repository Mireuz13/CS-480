# #44 — Remember What Matters *(Selective Long-Term Memory & MemGPT Pressure)*

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_virtual_context_memgpt`](../lectures/session_03_virtual_context_memgpt/slides_and_whiteboard.md)

## Objetivo
Construir un **almacén selectivo de memoria a largo plazo inspirado en MemGPT (Paper 05)**:
1. **Filtrado de importancia + bloqueo de secretos:** Descartar charla efímera (`importance < min_importance`) y **bloquear antes de persistir** cualquier API key, Bearer token, OTP o contraseña.
2. **Actualización sin contradicciones (*Slot Superseding*):** Cuando un hecho mutable cambia (`location: Lisboa -> Tokio`), marcar el registro previo como inactivo (`superseded_by`) para que las búsquedas futuras devuelvan únicamente la verdad vigente.
3. **Presión de Memoria MemGPT (`70%` / `100%`) y recuperación paginada:** Evaluar señales `"ok" | "memory_pressure_warning" | "flush_required"` y recuperar memorias activas respetando presupuesto de tokens.

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_044_selective_long_term_memory/test_solution.py -v -m "not live"
```
