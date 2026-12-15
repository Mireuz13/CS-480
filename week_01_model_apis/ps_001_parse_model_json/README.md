# `#01` — Get the JSON Out of a Model's Reply (`ps_001_parse_model_json`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Extraer y parsear de forma determinista el primer payload JSON válido (`dict` o `list`) desde la respuesta textual de un LLM, incluso cuando viene envuelto en prosa conversacional, bloques Markdown (```` ```json ````) o etiquetas `<think>...</think>`.

## ¿Qué se rompe en producción sin esto?
Incluso con `response_format` o instrucciones explícitas (*"Return ONLY valid JSON"*), los modelos en producción agregan preámbulos (`"Here is the JSON you requested:"`), bloques Markdown o cadenas de pensamiento `<think>` que contienen llaves `{}` intermedias, haciendo explotar un `json.loads(reply)` directo con `JSONDecodeError`.

```text
Respuesta cruda del LLM:
  "<think>El usuario pide {id: 1}</think>\nClaro, aquí tienes:\n```json\n{\"status\": \"ok\", \"items\": [1, 2]}\n```\nEspero te sirva."
                                                                    │
                     extract_json_from_reply(reply) ────────────────┘
                                                                    ▼
  Python dict: {"status": "ok", "items": [1, 2]}
```

## Contrato de Funciones (`starter.py`)

1. `strip_reasoning_blocks(text: str) -> str`
   - Elimina bloques cerrados `<think>...</think>` (insensible a mayúsculas/minúsculas, multilínea).
   - Si existe una etiqueta `<think>` abierta sin cerrar (respuesta truncada en pleno razonamiento), descarta desde `<think>` hasta el final.

2. `extract_json_from_reply(reply: str) -> dict[str, Any] | list[Any]`
   - Limpia primero los bloques `<think>...</think>`.
   - Prioridad 1: Si hay bloques cercados Markdown (```` ```json ... ``` ```` o ```` ``` ... ``` ````), intenta parsear su contenido en orden y retorna el primer `dict` o `list` válido.
   - Prioridad 2: Escanea el texto restante usando `json.JSONDecoder().raw_decode` en cada `{` o `[` para extraer el primer objeto o arreglo JSON válido (soportando llaves/corchetes dentro de strings JSON sin romperse).
   - Si no existe ningún JSON válido de tipo `dict` o `list` (ej. texto vacío, JSON truncado o primitivos sueltos como `"42"` o `"true"` fuera de objeto/lista), lanza `ValueError` con un mensaje descriptivo.

## Casos Borde que tu Código Debe Resistir
- Bloques `<think>` que contienen pseudo-JSON o llaves desbalanceadas (`<think>Probemos {"draft": </think> {"final": true}`).
- Múltiples bloques de código Markdown donde el primero es un ejemplo bash/texto y el segundo contiene el JSON real.
- Strings dentro del JSON que contienen llaves de cierre o comillas escapadas (`{"msg": "usa } y \" con cuidado"}`).
- Primitivos JSON sueltos en prosa (ej. `"Tengo 3 opciones y 100 tokens"` -> `3` es JSON válido para `json.loads`, pero **no** es `dict` ni `list`, debe ignorarse).

## Cómo Probar tu Solución

```bash
# En la terminal (VS Code o Antigravity):
uv run pytest week_01_model_apis/ps_001_parse_model_json/test_solution.py -v
```
