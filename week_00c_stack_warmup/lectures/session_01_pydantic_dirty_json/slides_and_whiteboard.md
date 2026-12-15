# Cápsula OpenMAIC (20 min): Validación Estricta con Pydantic v2, JSON Schema y Parsing Defensivo

- **Curso:** CS-480 · **Módulo 0C (`week_00c_stack_warmup`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un stack agéntico confiable combina `yield` para streams $O(1)$, `asyncio.gather` + `wait_for` con `@retry` exponencial para resiliencia concurrente, parsing defensivo de JSON sucio y contratos estrictos con Pydantic v2 (`BaseModel`, `Field`, `model_validate_json`, `model_json_schema()`).*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00c_stack_warmup/w00_01_pydantic_typing/starter.py` .. `w00_06_manual_json_schema/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prototipo local:
  TypedDict + json.loads(resp) + asyncio.gather(5_calls) + @retry simple  ──► ✅

En producción a las 03:00 AM:
  1) TypedDict acepta {"qty": "dos"} en runtime   ──► 💥 TypeError 3 capas después
  2) 1 llamada cuelga sin wait_for individual     ──► 💥 Las otras 4 tareas mueren esperando
  3) @retry sin backoff golpea API caída 3x/ms    ──► 💥 Baneo por rate limit (429)
  4) LLM responde ```json {...} ``` + schema roto ──► 💥 JSONDecodeError y tool sin args
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar una **línea divisoria roja** entre `Respuesta Caótica de Red / LLM` y `Núcleo Python`.
- Tachar `TypedDict` en frontera de red y `gather()` sin timeouts; escribir encima: **"Contratos en Runtime + Aislamiento de Fallos"**.

### Guion de Voz (Profesor IA)
> "En CS-480 vas a encadenar modelos que devuelven texto envuelto en Markdown, APIs que se cuelgan o responden lento y herramientas que exigen esquemas JSON precisos. Si confías en `TypedDict` creyendo que valida datos en ejecución, lanzas tareas asíncronas sin timeout individual o reintentas sin backoff exponencial, tu agente se cae en cadena al primer pico de tráfico. Hoy armamos las 6 piezas defensivas de tu caja de herramientas."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: La Cadena de Supervivencia del Stack

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Stream yield (Tokens)"] --> B["gather + wait_for (Timeout aislado)"]
    B --> C["@retry Backoff (1s, 2s, 4s)"]
    C --> D["Parser JSON Sucio (re + loads)"]
    D --> E["Pydantic v2 (model_validate_json)"]
    E --> F["Tool Schema (model_json_schema)"]
```

### Analogía Clave
- **Planta de ensamblaje con válvulas de aislamiento:**
  1. **Generador `yield` (`w00_02`):** Entrega cada token apenas sale de la línea (*streaming*) sin esperar a fabricar el lote completo en memoria.
  2. **`asyncio.gather` + `wait_for` + `@retry` (`w00_03`–`w00_04`):** Si una máquina se atasca, su temporizador individual corta esa estación sin parar las otras 4; si el fallo es transitorio, `@retry` espera `1s`, `2s`, `4s` (*exponential backoff*) antes de volver a intentar.
  3. **Parser JSON sucio (`w00_05`):** Retira el embalaje Markdown (```` ```json ````) y la prosa sobrante antes de leer los datos.
  4. **Pydantic v2 vs `TypedDict` y JSON Schema (`w00_01`, `w00_06`):** `TypedDict` es solo una etiqueta en papel para tu editor; `BaseModel` inspecciona tipos y restricciones `Field` en ejecución y genera con `model_json_schema()` el plano oficial para el LLM.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) TypedDict vs Pydantic v2 en runtime:
   class OrderTD(TypedDict): order_id: str; qty: int
   OrderTD({"order_id": 99, "qty": -5})            ──► ✅ ¡Pasa sin error en Python!

   class Order(BaseModel):
       order_id: str
       qty: int = Field(gt=0)
   Order.model_validate_json('{"order_id":99,"qty":-5}') ──► ❌ ValidationError exacto

2) wait_for en bloque vs wait_for por tarea:
   MAL:  await asyncio.wait_for(asyncio.gather(*tasks), timeout=2.0)  # 1 lenta mata 5!
   BIEN: await asyncio.gather(*(safe_wait_for(t, 2.0) for t in tasks)) # Aísla timeout

3) Schema de buscar_orden(order_id: str, incluir_items: bool = False):
   Manual / model_json_schema() ──► "required": ["order_id"]  (incluir_items NO es required!)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué instalar Pydantic v2 si ya tengo `TypedDict` y `json.loads()` en la librería estándar? ¡Y en `asyncio.gather`, envolver todo el `gather` en un solo `asyncio.wait_for(..., timeout=2.0)` es mucho más limpio que poner 5 `wait_for` individuales!"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `TypedDict` engaña en frontera de entrada:** Dibuja `OrderTD` en Python: los *type hints* desaparecen al ejecutar el archivo. Si el LLM envía `"qty": "muchos"` o omite un campo, `TypedDict` devuelve un `dict` corrupto que explota mucho después. `BaseModel.model_validate_json()` valida estructura, rangos (`Field`) y parsea en Rust en una sola pasada, además de exportar `model_json_schema()` para *tool calling*.
  2. **Por qué un `wait_for` global destruye la concurrencia:** Traza 4 tareas rápidas (`0.2s`) y 1 colgada (`10s`). Si envuelves `asyncio.gather` completo en `wait_for(..., 2.0)`, al segundo `2.0` Python cancela todo el `gather` y pierdes incluso el manejo granular por tarea; en cambio, envolver cada corrutina con su propio `wait_for` + `try/except TimeoutError` rescata las 4 respuestas sanas y marca solo la quinta como timeout.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Campos extra ignorados y coerción silenciosa en Pydantic v2** | `BuscarOrden(order_id="A1", incluir_item=True)` (typo sin `s`) | Con `extra='ignore'` (por defecto), Pydantic **descarta** `incluir_item` sin avisar y deja `incluir_items=False`. Usa `ConfigDict(extra="forbid")` cuando necesites detectar claves inventadas por el LLM, y valida restricciones con `Field(...)`. |
| **2. `@retry` capturando errores no recuperables o durmiendo mal** | `@retry(exceptions=(ValueError, ConnectionError))` sobre `json.loads` o sin limitar excepciones | Reintentar un `ValidationError` o `400` con backoff `1s -> 2s -> 4s` quema 7 segundos en un bug determinista que nunca cambiará. `@retry` debe aceptar la tupla exacta de **excepciones transitorias** y relanzar la última tras agotar los 3 reintentos. |
| **3. Regex greedy en JSON sucio y `"required"` omitido en Schema** | Texto con 2 bloques ```` ```json ```` o schema manual de `buscar_orden` sin `"required"` | `r"\{.*\}"` con `re.DOTALL` captura desde el primer `{` hasta el último `}` mezclando dos JSONs en uno inválido (usa regex no-greedy `.*?` por bloque o `raw_decode`). En JSON Schema, todo parámetro sin valor por defecto (`order_id`) **debe** listarse en `"required": ["order_id"]`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Analiza este esquema de Pydantic v2 y esta llamada concurrente:

```python
class BuscarOrden(BaseModel):
    order_id: str
    incluir_items: bool = False

async def run_batch():
    # Tarea 0 tarda 0.1s -> "ok"; Tarea 1 tarda 5.0s -> timeout=0.5s
    ...
```

¿Qué genera `BuscarOrden.model_json_schema()["required"]` y cómo debe diseñarse `run_batch()` para que el resultado de Tarea 0 no se pierda?

- **A)** `required == ["order_id", "incluir_items"]`; envolver `asyncio.gather` completo en un único `wait_for(..., 0.5)`
- **B)** `required == ["order_id"]`; aplicar `asyncio.wait_for` con `try/except TimeoutError` **individualmente** dentro de un wrapper por cada tarea en `asyncio.gather`
- **C)** `required == []`; pasar `return_exceptions=False` sin `wait_for`
- **D)** `TypedDict` genera automáticamente el mismo `model_json_schema()` en Python estándar

*(Respuesta correcta: **B**. Abre ahora `week_00c_stack_warmup/w00_01_pydantic_typing/starter.py` y avanza secuencialmente hasta `w00_06_manual_json_schema/starter.py`).*
