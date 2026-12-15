# #102 — Rewrite the Descriptions Until Requests Route Right *(Modo Debug)*

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Modo:** `debug` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_tool_description_engineering`](../lectures/session_03_tool_description_engineering/slides_and_whiteboard.md)

## Diagnóstico del Bug Silencioso
En [`starter.py`](./starter.py), el catálogo `SUPPORT_TOOL_CATALOG` y el enrutador `score_and_route` ejecutan sin errores de sintaxis, pero sufren **dos fallos silenciosos clásicos**:
1. **Descripciones vagas e intercambiadas:** `refund_payment` y `cancel_subscription` tienen textos copiados/confusos y carecen de límites positivos claros y cláusulas negativas (`DO NOT use when: ...`), causando colisiones masivas entre reembolsos, cancelaciones, tarjetas y facturas.
2. **Router ciego a cláusulas negativas:** Aunque alguien añada `"DO NOT use when: cancelling recurring subscriptions"` en una descripción, el scorer ingenuo suma coincidencias léxicas sobre toda la cadena sin separar la sección positiva de la sección de exclusión negativa (¡convirtiendo los anti-ejemplos en disparadores positivos!).

## Misión
Corrige [`starter.py`](./starter.py) reescribiendo descripciones contrastivas precisas y actualizando `score_and_route` para respetar límites negativos `DO NOT use when:`.

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/ps_102_debug_tool_descriptions_routing/test_solution.py -v -m "not live"
```
