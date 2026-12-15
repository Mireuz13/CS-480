# `w00_05` — Parser Defensivo de JSON Sucio (`w00_05_dirty_json_parser`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `stack` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Extraer y parsear uno o múltiples payloads JSON válidos (`dict` o `list`) desde salidas sucias de un LLM envueltas en cercos Markdown (```` ```json ````) o prosa conversacional usando `re`, `json.loads` y `json.JSONDecoder().raw_decode`.

## ¿Qué se rompe en producción sin esto?
Un LLM frecuentemente rodea su respuesta con explicaciones (`"Aquí está tu JSON:"`), bloques de código de ejemplo (```` ```bash ````) o llaves sueltas en texto natural (`{id}`). Llamar `json.loads(respuesta)` falla en producción, y un regex ingenuo `\{.*\}` se rompe cuando hay múltiples bloques o llaves dentro de strings JSON.

```text
  Texto LLM: "Paso [1]:\n```bash\necho '{\"fake\": 1}'\n```\n```json\n{\"real\": true}\n```"
                   │
                   ├─▶ Ignora cercos no-JSON (```bash ... ```)
                   ├─▶ Prioriza cercos ```json / ``` con json.loads + raw_decode
                   └─▶ Fallback: escanea prosa restante con raw_decode
                            │
                            ▼
                 parse_dirty_json(...) ──▶ {"real": True}
```

## Contrato de Funciones (`starter.py`)

1. `parse_dirty_json(raw_text: str) -> dict[str, Any] | list[Any]`
   - Valida que `raw_text` sea un `str` no vacío (si es vacío o no es `str`, lanza `ValueError`).
   - Prioridad 1: busca cercos Markdown vacíos o etiquetados como `json` (```` ```json ... ``` ```` o ```` ``` ... ``` ````), ignorando cercos de otros lenguajes (`bash`, `python`, `yaml`, etc.), y retorna el primer `dict` o `list` válido.
   - Prioridad 2: si ningún cerco produjo JSON válido, escanea el texto limpio (sin cercos no-JSON) con `json.JSONDecoder().raw_decode` en cada `{` o `[`.
   - Ignora primitivos sueltos (`42`, `"hola"`, `true`) y llaves inválidas; si no hay ningún `dict`/`list` válido (ausencia o JSON truncado), lanza `ValueError`.

2. `parse_all_dirty_json(raw_text: str) -> list[dict[str, Any] | list[Any]]`
   - Extrae **todos** los contenedores JSON válidos (`dict` o `list`) presentes en `raw_text` en orden de aparición, ignorando cercos no-JSON (`bash`, `python`, etc.) y sin duplicar objetos anidados.
   - Si `raw_text` no es `str`, está vacío o no contiene ningún contenedor JSON válido, lanza `ValueError`.

## Casos Borde que tu Código Debe Resistir
- Cercos de código no-JSON (```` ```bash\ncurl -d '{"fake": 1}'\n``` ````) antes del JSON real: nunca deben parsearse como respuesta válida.
- Marcadores como `[1]` en prosa antes de un cerco ```` ```json ````: la prioridad de cercos debe preferir el bloque ```` ```json ````.
- Primer bloque ```` ```json ```` truncado seguido de un segundo bloque ```` ```json ```` válido: debe recuperar el segundo.
- Múltiples bloques JSON independientes o múltiples objetos en la respuesta (con llaves y comillas escapadas dentro de strings).
- Ausencia total de JSON, solo primitivos (`"Tengo 3 ideas"`), o JSON truncado (`{"a": [1, 2`): deben lanzar `ValueError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_05_dirty_json_parser/test_solution.py -v
```
