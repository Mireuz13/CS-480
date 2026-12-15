# `#36` — Parse JSON From a Stream (`ps_036_parse_stream_json`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Construir un parser incremental (`IncrementalJsonParser`) capaz de devolver la mejor vista parcial parseable (`dict` o `list`) conforme llegan fragmentos JSON por *streaming*, cerrando provisionalmente estructuras abiertas y descartando elementos colgantes incompletos hasta validar el JSON final exacto.

## ¿Qué se rompe en producción sin esto?
Si una UI o agente espera a que termine todo el stream antes de llamar a `json.loads()`, el usuario ve la pantalla congelada segundos enteros; si llama a `json.loads()` sobre cada fragmento crudo, explota con `JSONDecodeError`, y un parche ingenuo que solo agrega `"` o `}` al final se rompe ante claves colgantes (`"b":`), escapes partidos (`"hi\u00`) o números incompletos (`-`, `1.`).

```text
Fragmento 1: '{"user": "A'           ──► feed() ──► {"user": "A"}
Fragmento 2: 'da", "items": [1, 2'    ──► feed() ──► {"user": "Ada", "items": [1, 2]}
Fragmento 3: ', {"k": '               ──► feed() ──► {"user": "Ada", "items": [1, 2, {}]}
Fragmento 4: '"ok"}]}'                ──► feed() ──► {"user": "Ada", "items": [1, 2, {"k": "ok"}]} (is_complete=True ✅)
```

## Contrato de Clases y Funciones (`starter.py`)

1. `IncrementalJsonParser`:
   - `is_complete -> bool`: `True` únicamente cuando el objeto o arreglo raíz se ha cerrado por completo.
   - `feed(chunk: str) -> dict[str, Any] | list[Any] | None`:
     - Ingiere el siguiente fragmento JSON (validando sintaxis estricta; lanza `ValueError` ante caracteres o escapes inválidos, comas colgantes antes de `}`/`]`, o basura no blanca tras cerrar la raíz).
     - Si aún no comenzó `{` o `[`, retorna `None`.
     - Si está completo, retorna el `dict` o `list` validado exacto.
     - Si está en progreso, repara provisionalmente strings abiertos (recortando escapes `\` o `\uXXXX` incompletos al final), cierra contenedores abiertos en `stack` y descarta claves sin valor (`{"a": 1, "b":`), comas colgantes o literales/números incompletos (`tr`, `-`, `1.`, `1e+`).
   - `current() -> dict[str, Any] | list[Any] | None`: devuelve la vista parcial/final actual sin agregar texto nuevo.
   - `finalize() -> dict[str, Any] | list[Any]`: retorna el resultado completo si `is_complete` es `True`; si el stream quedó truncado o vacío, lanza `ValueError`.
   - `reset() -> None`: reinicia el estado del parser para reutilizar la instancia.

2. `parse_partial_json(text: str) -> dict[str, Any] | list[Any] | None`:
   - Función auxiliar de un solo uso que alimenta `text` a un `IncrementalJsonParser` y devuelve la mejor vista parcial o completa (`None` si solo hay espacios en blanco).

## Casos Borde que tu Código Debe Resistir
- Claves colgantes en varios niveles: `{"a": 1, "b"` -> `{"a": 1}`; `{"a": 1, "b": ` -> `{"a": 1}`; `{"a": {"nested": ` -> `{"a": {}}`.
- Escapes partidos en frontera de chunk dentro de strings: `'{"msg": "hola\\'` -> `{"msg": "hola"}`; `'{"msg": "hi\\u00'` -> `{"msg": "hi"}`; doble barra `'{"path": "C:\\\\'` -> `{"path": "C:\\"}`.
- Números y literales incompletos: `'[1, -'` -> `[1]`; `'[1, 2.'` -> `[1]`; `'[1, tru'` -> `[1]`; mientras que `'[1, 2'` -> `[1, 2]`.
- Llaves/corchetes/comillas escapadas dentro de strings (`'{"code": "a[0] = {\"x\": 1}"'`) sin confundir el stack estructural.
- Sintaxis inválida real (`'{"a": 1, }'`, `'{"n": 01}'`, `'{"ok": truex}'`, texto raíz distinto de `{`/`[`) debe lanzar `ValueError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_036_parse_stream_json/test_solution.py -v
```
