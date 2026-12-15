# MP5 Parte 1 (Proyecto 05): Build the Tools for a Support Desk

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Alcance:** 28 pasos · ~3h · Integración completa del plano de herramientas para un Support Desk en producción: generación automática de contratos JSON Schema, descripciones contrastivas sin colisiones, filtrado dinámico RBAC + presupuesto de tokens, aduana estricta anti-alucinaciones (`additionalProperties: False`, bloqueo de `bool`-as-`int`) y errores accionables sin fuga de secretos.

## Etapas en [`starter.py`](./starter.py)
1. **Etapa 1 — Contratos JSON Schema desde Python (`build_tool_spec`):** Inspección por firma tipada (`Literal`, `bool` antes de `int`, `list[T]`, opcionales, `additionalProperties=False`).
2. **Etapa 2 — Registro RBAC y Filtrado Dinámico (`SupportToolPlatform.select_tools`):** Bloquear tools no autorizadas para el rol actual **antes** del ranking, respetar `pinned_tools` y cumplir el presupuesto `token_budget`.
3. **Etapa 3 — Enrutamiento Contrastivo con Cláusulas Negativas (`route_support_query`):** Diferenciar `lookup_ticket`, `refund_charge`, `update_card` y `escalate_ticket`, devolviendo `None` ante consultas conceptuales o empates ambiguos.
4. **Etapa 4 — Despacho Seguro + Aduana Estricta + Errores Accionables (`SupportToolPlatform.execute_call`):** Rechazar claves extra, tipos falsos y violaciones de rango/enum convirtiéndolos en `ActionableError` recuperable (`retryable=True`) vs permiso denegado (`retryable=False`) con redacción automática de DSNs/tokens/rutas.

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/mp05_part1_support_desk_tools/ -v
```
