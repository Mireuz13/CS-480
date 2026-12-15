# Cápsula OpenMAIC (20 min): Estado Conversacional, Auto-Reparación JSON y Respuestas Truncadas

- **Curso:** CS-480 · **Semana 2 (`week_02_context_engineering`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un LLM es completamente stateless entre llamadas HTTP: tu código debe aislar y copiar el historial por sesión sin mutación compartida, reparar JSON inválido mediante reprompting dirigido con el error exacto de parsing/validación, y continuar respuestas cortadas por `finish_reason == "length"` empalmando fronteras léxicas sin duplicar ni partir palabras.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_02_context_engineering/ps_061_carry_conversation_state/starter.py`, `ps_062_reprompt_invalid_json/starter.py` y `ps_063_continue_truncated_reply/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu script local (1 usuario, respuestas de 50 tokens):
  messages = []  ->  call(messages)  ->  json.loads(reply)  ✅

En producción con tráfico concurrente (03:00 AM):
  1) def __init__(self, history=[]):     ──► 💥 Usuario B lee secretos del Usuario A (aliasing)
  2) Reintentar JSON roto con mismo prompt──► 💥 Repite el mismo ValidationError hasta agotar retries
  3) finish_reason == "length" ignorado   ──► 💥 JSON partido a la mitad o "...solicisolicitud" al unir
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **3 sellos de falla** sobre una llamada `POST /chat/completions`: **Estado Stateless (Sin memoria)**, **Fuga por Aliasing**, **Corte por `max_tokens`**.
- Tachar `history=[]` compartido y `"Continúa: " + reply2` con concatenación ciega; escribir encima: **"Copia Defensiva · Reprompt con Error Exacto · Empalme Sin Solapamiento"**.

### Guion de Voz (Profesor IA)
> "A diferencia de una base de datos, un endpoint LLM tiene amnesia total entre peticiones: cada turno exige reenviar la conversación completa. Si por descuido compartes una lista mutable entre sesiones o mutas el historial recibido por referencia, mezclas conversaciones de clientes distintos. Si un JSON falla la validación de Pydantic y reintentas sin mostrarle el error exacto, el modelo repite el mismo fallo. Y si `finish_reason` llega como `'length'`, concatenar a ciegas rompe palabras o duplica fragmentos. Hoy blindamos esas tres capas."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Estado Aislado y Ciclo de Recuperación

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Turno Usuario + Sesión Aislada (ps_061)"] --> B["Copia defensiva de messages"]
    B --> C["Llamada al Modelo"]
    C -->|"finish_reason == 'length'"| D["Continuar + Empalmar Overlap (ps_063)"]
    D -->|"stop o max_continuations"| E["Validar JSON / Schema"]
    C -->|"finish_reason == 'stop'"| E
    E -->|"JSON/Pydantic Error"| F["Reprompt Dirigido: Reply + Error Exacto (ps_062)"]
    F -->|"attempt <= max_repairs"| C
    E -->|"Válido"| G["Commit atómico al historial de sesión"]
```

### Analogía Clave
- **Expediente médico sellado + Corrector con lápiz rojo + Cinta con empalme exacto:**
  1. **Carpetas aisladas por paciente (`ps_061`):** Cada sesión posee su propia copia profunda de mensajes (`copy.deepcopy` o copia explícita de cada `dict`). Ninguna lista compartida ni referencia externa puede contaminar otra sesión o bifurcación.
  2. **Devolver la hoja marcada en rojo (`ps_062`):** Si el JSON no parsea o Pydantic rechaza un campo (`ValidationError`), no reenvías el prompt original a ciegas: inyectas temporalmente la respuesta errónea como turno `assistant` y un turno `user` con el **error exacto** (`línea/columna` o `campo/tipo inválido`) para que el modelo corrija solo el defecto.
  3. **Coser la cinta cortada (`ps_063`):** Cuando `finish_reason == "length"`, envías lo ya generado como contexto parcial y pides continuar exactamente donde quedó, eliminando cualquier solapamiento sufijo-prefijo al unir los fragmentos.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Bug silencioso de estado compartido (ps_061):
   ❌ class Agent: def __init__(self, history=[]): self.history = history
      a, b = Agent(), Agent()  ->  a.history is b.history == True  💥 Fuga entre sesiones!
   ✅ self.history = [dict(m) for m in (history or ())]   # + devolver copia al leer

2) Reprompting dirigido con error exacto (ps_062):
   Intento 1 -> '{"amount": "veinte", "ok": true}'
   Error     -> ValidationError: amount -> Input should be a valid integer
   Reprompt  -> [..., assistant: '{"amount": "veinte", ...}',
                      user: 'Error exacto: amount -> valid integer. Corrige y devuelve SOLO JSON.']
   Intento 2 -> '{"amount": 20, "ok": true}' ✅  (sin ensuciar el historial limpio tras reparar)

3) Continuación transparente sin duplicar ni partir palabras (ps_063):
   Chunk 1 (finish_reason="length"): "El límite aprobado es de cincu"
   Chunk 2 (finish_reason="stop"):   "cincuenta millones de tokens."
   Overlap sufijo("cincu") == prefijo("cincu") -> recorta 5 chars -> "... de cincuenta millones de tokens." ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, en `ps_062`, si subo la temperatura a `0.7` y simplemente vuelvo a llamar al modelo con el prompt original sin pasarle la respuesta rota, ¿no gasto menos tokens? Y en `ps_063`, ¿por qué no basta hacer `' '.join([parte1, parte2])`?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué reintentar a ciegas en `ps_062` falla:** A `temperature=0.0` (lo estándar para extracción estructurada) el modelo devolverá **exactamente el mismo JSON inválido** una y otra vez. Incluso con `temperature=0.7`, no sabe si falló por una coma extra, por una clave faltante o por un tipo `str` en lugar de `int`. Inyectar la respuesta fallida + el mensaje exacto de `JSONDecodeError` o `ValidationError` dirige la corrección en 1 solo paso, y aislar ese intercambio de reparación evita contaminar el historial de la conversación principal.
  2. **Por qué `' '.join` destruye `ps_063`:** Si el corte por `max_tokens` ocurrió en mitad de una palabra (`"cincu"` + `"enta"`) o de una clave JSON (`'{"stat'` + `'us": "ok"}'`), insertar un espacio produce `"cincu enta"` o `'{"stat us": "ok"}'`. Y si el modelo retoma repitiendo los últimos caracteres (`"cincu"` -> `"cincuenta..."`), concatenar directo genera `"cincucincuenta"`. Solo el cálculo del mayor solapamiento exacto sufijo-prefijo (`longest suffix-prefix overlap`) reconstruye el texto intacto.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Aliasing o mutación de historial externo (`ps_061`)** | `shared = [{"role": "user", "content": "hola"}]`; creas `s1 = Chat(shared)` y `s2 = Chat(shared)`, o llamas `s1.messages().append(...)` | Cada sesión debe clonar defensivamente al recibir `history` y al exponer su historial (`copy.deepcopy` / copia de dicts). Agregar turnos en `s1` jamás debe modificar `shared` ni aparecer en `s2`. |
| **2. Reparación fallida que contamina el historial o bucle sin fin (`ps_062`)** | `max_repairs=2` y el modelo devuelve JSON inválido 3 veces seguidas (o logra repararlo al intento 2) | Detenerse estrictamente al alcanzar `max_repairs` lanzando una excepción explícita con el último error. Si logra reparar, no dejar los borradores rotos ni los prompts de error dentro del historial persistente de la sesión. |
| **3. `finish_reason == "length"` infinito o progreso vacío (`ps_063`)** | El modelo responde `""` (vacío) o repite exactamente el mismo sufijo con `finish_reason="length"` en cada continuación | Cortar mediante `max_continuations` y abortar de inmediato si el nuevo fragmento tras eliminar el overlap queda vacío (progreso nulo), evitando bucles infinitos y facturas desbocadas. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Auditas una sesión agéntica con estos 3 eventos consecutivos:
1. Inicializas `sesion_a = AgentSession()` y `sesion_b = AgentSession()`, donde `__init__` usaba `history: list[dict] = []` asignado directo sin copiar.
2. En `sesion_a`, el primer turno devuelve `finish_reason="length"` con `"{\"resumen\": \"Sistema opera"` y la continuación (`finish_reason="stop"`) devuelve `"operativo\", \"codigo\": \"200\"}"`.
3. Al validar con Pydantic, falla porque `codigo` debe ser `int`, no `str`.

¿Qué ocurrió y cuál es la recuperación correcta?

- **A)** `sesion_b` hereda los mensajes de `sesion_a`; la unión correcta es `"{\"resumen\": \"Sistema opera operativo\", ...}"` y el reprompt repite el prompt original sin el error
- **B)** `sesion_b` comparte la misma lista mutable que `sesion_a` (fuga de estado); la continuación detecta el overlap `"opera"` y cose `"operativo"`; y el reprompt envía el JSON fallido + el error exacto de Pydantic (`codigo` debe ser `int`) para repararlo
- **C)** El `finish_reason="length"` se descarta automáticamente y se relanza `ValueError` sin intentar continuar
- **D)** El overlap entre `"opera"` y `"operativo"` duplica `"opera"` quedando `"operaoperativo"` para no perder letras

*(Respuesta correcta: **B**. Abre ahora `week_02_context_engineering/ps_061_carry_conversation_state/starter.py`, sigue con `ps_062_reprompt_invalid_json/starter.py` y cierra el bloque con `ps_063_continue_truncated_reply/starter.py`).*
