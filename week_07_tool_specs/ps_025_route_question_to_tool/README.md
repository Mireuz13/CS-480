# #25 — Route a Question to the Right Tool

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_argument_validation_routing`](../lectures/session_02_argument_validation_routing/slides_and_whiteboard.md)

## Objetivo
Construir un **enrutador calibrado de consultas hacia herramientas** capaz de:
- Elegir la herramienta exacta cuando hay confianza clara.
- **No invocar ninguna herramienta (`no_tool`)** cuando la consulta es conceptual/fuera de dominio y ningún candidato supera `min_confidence`.
- Detectar **empates ambiguos** cuando los dos primeros candidatos están demasiado próximos (`margin < ambiguity_margin`) en modo de intención única, solicitando aclaración antes de ejecutar una API incorrecta.
- Soportar rutas múltiples ordenadas cuando `allow_multi_tool=True` y múltiples herramientas superan un umbral alto independiente.

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/ps_025_route_question_to_tool/test_solution.py -v -m "not live"
```
