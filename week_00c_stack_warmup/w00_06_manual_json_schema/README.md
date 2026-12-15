# `w00_06` — JSON Schema Manual vs `model_json_schema()` (`w00_06_manual_json_schema`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `stack` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Construir a mano el JSON Schema estricto de `buscar_orden(order_id: str, incluir_items: bool = False)` y verificar su equivalencia estructural contra `BuscarOrdenArgs.model_json_schema()` generado por Pydantic v2.

## ¿Qué se rompe en producción sin esto?
Las APIs de *tool calling* esperan un JSON Schema preciso (`type`, `properties`, `required`, `additionalProperties: false`). Olvidar `additionalProperties: false` permite que el modelo alucine parámetros inexistentes (`limit=99`), y marcar por error un parámetro con valor por defecto como `required` rompe las llamadas del LLM cuando omite el parámetro opcional.

```text
  Firma Python:
    buscar_orden(order_id: str, incluir_items: bool = False)
         │
         ├──▶ manual_buscar_orden_schema()  ──┐
         │                                    ├──▶ compare_schemas(...) ──▶ [] (equivalentes)
         └──▶ BuscarOrdenArgs (Pydantic v2) ──┘
               .model_json_schema()
```

## Contrato de Clases y Funciones (`starter.py`)

1. `manual_buscar_orden_schema() -> dict[str, Any]`
   - Retorna el diccionario JSON Schema escrito manualmente para `buscar_orden(order_id: str, incluir_items: bool = False)`:
     - `"type": "object"`
     - `"additionalProperties": False`
     - `"properties"`:
       - `"order_id"`: `{"type": "string", ...}`
       - `"incluir_items"`: `{"type": "boolean", "default": False, ...}`
     - `"required": ["order_id"]`

2. `BuscarOrdenArgs(BaseModel)`
   - Configura `model_config = ConfigDict(extra="forbid")` para emitir `"additionalProperties": false` en `model_json_schema()`.
   - Define `order_id: str` obligatorio e `incluir_items: bool = Field(default=False, ...)`.

3. `compare_schemas(manual_schema: Mapping[str, Any], generated_schema: Mapping[str, Any]) -> list[str]`
   - Compara estructuralmente dos esquemas ignorando metadatos cosméticos (`title`, `description`) y retorna una lista de discrepancias (lista vacía `[]` si coinciden):
     - `type` de nivel superior (`"object"`).
     - `additionalProperties` (recordando que en JSON Schema omitirlo equivale a `True`, y diferenciando estrictamente tipos como `bool` vs `int`).
     - Conjunto de campos `required` (sin importar orden).
     - Conjunto de claves en `properties`, junto con el `type` y el `default` (presencia, valor y tipo exacto) de cada propiedad.

4. `schemas_match_structurally(manual_schema: Mapping[str, Any], generated_schema: Mapping[str, Any]) -> bool`
   - Retorna `True` si `compare_schemas(manual_schema, generated_schema)` está vacío.

## Casos Borde que tu Código Debe Resistir
- Comparar `False` vs `0` en `"default"` o `"additionalProperties"` (en Python `False == 0` es `True`, pero en JSON Schema `boolean` != `integer`).
- Orden distinto en `"required"` (ej. `["a", "b"]` vs `["b", "a"]`) debe considerarse equivalente.
- Diferencias cosméticas en `"title"` o `"description"` entre el esquema manual y el de Pydantic no deben marcar error.
- `BuscarOrdenArgs` debe rechazar argumentos extra desconocidos (`extra="forbid"`).

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_06_manual_json_schema/test_solution.py -v
```
