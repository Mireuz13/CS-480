# Cápsula OpenMAIC (20 min): Ensamblaje de Streams SSE y Parsing Incremental de JSON

- **Curso:** CS-480 · **Semana 1 (`week_01_model_apis`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un stream agéntico de producción decodifica bytes UTF-8 de forma incremental, ensambla texto y `tool_calls` indexados por `index` sin perder `finish_reason`/`usage`, cierra JSON parcial con una máquina de estados léxica segura para render progresivo y converge en `MP1: ModelClient`.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_01_model_apis/ps_065_assemble_stream_reply/starter.py`, `ps_036_parse_stream_json/starter.py` y `mp01_model_client/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En la demo feliz:
  stream -> "".join(chunk.text) -> json.loads(final_text)  ✅ (usuario espera 12s)

En producción en vivo (streams paralelos + UI progresiva):
  1) b'{"msg":"caf\xc3' + b'\xa9"}'  ──► 💥 .decode("utf-8") por chunk lanza UnicodeDecodeError
  2) 2 tool_calls intercalados [0,1,0]──► 💥 Pegar a tool_calls[-1] mezcla argumentos y pisa name=None
  3) json.loads(partial_stream)      ──► 💥 UI congelada 12s, o cerrar con "}" rompe en '{"a":1,"b\'
  4) Chunk final choices=[] + usage  ──► 💥 choices[0] lanza IndexError y pierdes el costo real
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **4 carriles paralelos** saliendo del stream SSE: `Bytes -> UTF-8 IncrementalDecoder`, `Deltas Texto`, `Cubetas tool_calls[index]`, `Auto-Closer JSON parcial` — convergiendo todos dentro de una caja mayor llamada **`MP1: ModelClient`**.
- Tachar `chunk_bytes.decode("utf-8")` y `tool_calls[-1]`; escribir encima: **"Decodifica por estado · Indexa por `index` · Cierra con pila LIFO"**.

### Guion de Voz (Profesor IA)
> "Streaming no es solo imprimir letras en pantalla. En producción, la red parte un carácter UTF-8 de 2 bytes entre dos paquetes TCP, el modelo emite dos llamadas a herramientas en paralelo intercalando deltas por `index`, y la interfaz quiere mostrar tarjetas JSON en vivo antes de que termine la respuesta. Hoy cerramos la Semana 1 ensamblando todas esas piezas dentro de la arquitectura unificada de `MP1: ModelClient`."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Ensamblador de Stream y Arquitectura `MP1`

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Chunks SSE (bytes/eventos)"] --> B["UTF-8 IncrementalDecoder"]
    B --> C{"Ensamblador de Deltas"}
    C -->|"delta.content"| D["Texto + Auto-Closer JSON Parcial"]
    C -->|"delta.tool_calls"| E["Cubetas por index (0, 1, ...)"]
    C -->|"finish_reason / usage"| F["Control de Truncamiento y Costo"]
    D --> G["MP1: ModelClient (Historial + Retries + JSON + Stream)"]
    E --> G
    F --> G
```

### Analogía Clave
- **Subtitulador en vivo + Constructor con andamios temporales (`MP1`):**
  1. **Decodificador UTF-8 incremental:** Guarda en memoria los bytes incompletos de un carácter multibyte (`é`, emojis `🚀`) hasta que llegue el siguiente chunk, sin lanzar `UnicodeDecodeError` ni insertar `\ufffd`.
  2. **Clasificador por `index` (`ps_065`):** Cada `tool_call` tiene su propia gaveta `buckets[tc["index"]]`. Si el chunk 0 crea `id`/`name` y el chunk 2 trae solo `arguments` con `name=None`, concatenas `arguments` y solo actualizas `id`/`name` cuando no son `None`.
  3. **Auto-closer JSON progresivo (`ps_036`):** Escanea el prefijo recibido con una pila de contenedores (`{` / `[`) y estado de comillas/escapes; recorta colas sintácticamente incompletas y coloca andamios temporales (`"`, `]`, `}`) para que `json.loads()` entregue los campos ya completos.
  4. **`MP1: ModelClient` (`mp01`):** Fachada unificada de la Semana 1 que integra **historial de mensajes + retries con Full Jitter + streaming + continuación si `finish_reason == "length"` + parsing JSON + cálculo de costo**.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Tool calls fragmentados intercalados (ps_065):
   Delta A: {"index": 0, "id": "c0", "function": {"name": "clima", "arguments": "{\"c"}}
   Delta B: {"index": 1, "id": "c1", "function": {"name": "hora",  "arguments": "{\"t"}}
   Delta C: {"index": 0, "id": None, "function": {"name": None,    "arguments": "ity\":\"Lima\"}"}}
   ──► buckets[0].args == '{"city":"Lima"}'  (name="clima" intacto!) | buckets[1].args == '{"t' ✅

2) Parsing progresivo de JSON parcial (ps_036):
   Prefijo vivo: '{"user": "Ana", "tags": ["ai", "ag\\'
   Paso 1: dentro de string + escape "\" colgante -> quitar "\" y cerrar '"' -> '... "ag"'
   Paso 2: pila abierta ['{', '['] -> cerrar en orden LIFO ']' luego '}'
   Resultado:    '{"user": "Ana", "tags": ["ai", "ag"]}' ──► json.loads() ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿de verdad necesito una máquina de estados con pila y detección de escapes para el JSON parcial? ¿No basta agregar `}` al final cuando `count('{') > count('}')`, y para `tool_calls` ir añadiendo los argumentos siempre en `tool_calls[-1]`?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `tool_calls[-1]` falla en paralelo:** Traza `Delta A (index=0)` -> `Delta B (index=1)` -> `Delta C (index=0)`. Si pegas `Delta C` en `tool_calls[-1]`, ¡inyectas `"ity\":\"Lima\"}"` dentro de la herramienta `hora` (`index=1`) y corrompes ambas llamadas! Indexar por `tc["index"]` en un `dict` es obligatorio.
  2. **Por qué contar llaves falla en JSON parcial:** Dibuja `'{"a": 1, "b": "hola\\'`. Si solo agregas `}`, falla por string sin cerrar; si agregas `"}` sin quitar el `\` final, `\"` se convierte en una **comilla escapada** y el string sigue abierto; y en `'{"a": 1, "b": '` hay una clave sin valor tras los dos puntos. Solo una máquina de estados léxica (estado string/escape + pila `{`/`[` + poda de cola incompleta) produce JSON válido en cada token.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Carácter UTF-8 multibyte cortado entre chunks** | Chunk 1: `b'{"nota":"ok \xf0\x9f'` · Chunk 2: `b'\x9a\x80"}'` (`🚀` = 4 bytes) | Nunca llamar `chunk.decode("utf-8")` aislado. Usar `codecs.getincrementaldecoder("utf-8")()` para retener los bytes parciales hasta completar el punto de código sin corromper ni lanzar error. |
| **2. Coma colgante, clave truncada o `\` final en JSON parcial** | `'{"a": 1, "k'` · `'{"a": 1, "k": '` · `'{"s": "fin\\'` | Eliminar el escape `\` colgante antes de cerrar `"`; si el JSON quedó tras una coma `,` o clave incompleta sin valor (`"k"` / `"k":`), podar ese fragmento incompleto antes de cerrar la pila LIFO de `]` y `}`. |
| **3. Chunk final solo con `usage` (`choices=[]`) o `finish_reason="length"` en `MP1`** | Último evento: `{"choices": [], "usage": {"prompt_tokens": 50, "completion_tokens": 20}}` | Verificar `if chunk.get("choices"):` antes de indexar `choices[0]` (evita `IndexError`); capturar `usage` y, en `MP1: ModelClient`, si `finish_reason == "length"`, disparar continuación o reportar truncamiento explícitamente. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu stream SSE entrega los siguientes eventos de `tool_calls` y tu UI progresiva recibe un fragmento JSON parcial en bytes:
1. Deltas de tool calls: `(index=0, name="buscar", args='{"q":')` -> `(index=1, name="sumar", args='{"a":')` -> `(index=0, name=None, args='"llm"}')`.
2. Fragmento JSON parcial decodificado: `'{"paso": 1, "items": ["uno", "do\\'`.

¿Qué produce el ensamblador + parser incremental y cómo se integra esto en `MP1: ModelClient`?

- **A)** `tool_calls[1]` recibe `"llm"}'` y sobrescribe su `name` con `None`; el JSON parcial se cierra como `'{"paso": 1, "items": ["uno", "do\\"]}'`
- **B)** `tool_calls[0]` ensambla `name="buscar"` y `args='{"q":"llm"}'`; el parser progresivo recorta el `\` final, cierra `"` y luego `]` y `}` generando `{"paso": 1, "items": ["uno", "do"]}`; y `MP1` unifica ese stream con historial, retries, validación JSON y costo
- **C)** El parser progresivo lanza `ValueError` porque `"do\` está incompleto y bloquea la UI hasta el `[DONE]`
- **D)** El chunk final con `choices=[]` borra `usage` y anula `finish_reason`

*(Respuesta correcta: **B**. Abre ahora `week_01_model_apis/ps_065_assemble_stream_reply/starter.py`, sigue con `ps_036_parse_stream_json/starter.py` e integra toda la Semana 1 en `mp01_model_client/starter.py`).*
