# PS-094 · Answer In One Call, Not Five (`batch_into_single_model_call`)

> **Modalidad:** `optimize` · **Categoría:** `stdlib` · **Dificultad:** `easy`

## Problema
`starter.py` ya funciona y produce las clasificaciones esperadas, pero envía **1 llamada al modelo por cada ítem** (`5` llamadas secuenciales con `200` tokens de instrucción repetida cada vez = `1,000` tokens desperdiciados solo en prefijo).

Tu tarea es refactorizar `classify_and_extract_batch` para agrupar múltiples ítems en **una sola llamada estructurada** (respetando `max_batch_size` si el lote es gigante) y mapear cada predicción de vuelta por su `item_id` incluso si el modelo devuelve el array JSON desordenado.

## Requisitos Cuantitativos (verificados por `test_solution.py`)
1. Exactitud funcional 100% en casos con 0, 1, 5 y 10 ítems (incluso respuestas JSON desordenadas por `id`).
2. Para 5 ítems con `max_batch_size=10`: `client.call_count <= 1`.
3. Reducción drástica de tokens de entrada (`client.total_prompt_tokens <= 450` vs `> 1000` en el baseline ingenuo).
