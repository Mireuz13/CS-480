# Cápsula OpenMAIC (20 min): Extracción y Validación Determinista de JSON desde Respuestas LLM

- **Curso:** CS-480 · **Semana 1 (`week_01_model_apis`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *La salida de un LLM es texto estocástico no confiable; la frontera hacia tu código debe ser un parser determinista por capas (`strip <think>` -> `fences` -> `raw_decode` -> `schema validation`).*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_01_model_apis/ps_001_parse_model_json/starter.py` y `ps_002_validate_structured_output/`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu notebook (1 prueba):
  LLM  ──►  '{"action": "refund", "amount": 25}'  ──► json.loads() ✅

En producción a las 03:00 AM (10,000 llamadas):
  LLM  ──►  "<think>¿Debo usar {amount: 25}?</think>
             ¡Claro! Aquí tienes el JSON:
             ```json
             {\"action\": \"refund\", \"amount\": 25}
             ```"
                                                  ──► json.loads() 💥 JSONDecodeError
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar una **línea roja vertical** entre `LLM (Mundo Probabilístico)` y `Python Runtime (Mundo Determinista)`.
- Tachar `json.loads(reply)` directo y escribir encima: **"Frontera de Descontaminación"**.

### Guion de Voz (Profesor IA)
> "Imagina que tu agente de soporte procesa reembolsos. En tus pruebas locales, el modelo devuelve un JSON perfecto. Lo despliegas el viernes y el sábado cae el servicio porque un modelo razonador agregó un bloque `<think>` con llaves rotas adentro, o envolvió la respuesta en triple backtick Markdown. Hoy construimos el blindaje exacto de esa frontera."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: El Modelo Mental del Embudo de 4 Filtros

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Texto Crudo LLM"] --> B["1. Cortar <think>"]
    B --> C["2. Bloques ```json```"]
    C --> D["3. Escáner raw_decode"]
    D --> E["4. Contrato / Schema"]
    E --> F["dict / BaseModel Seguro"]
```

### Analogía Clave
- **Aduana aeroportuaria:**
  1. **Descartar borradores mentales (`<think>`):** Lo que el modelo "pensó en voz alta" puede contener JSONs falsos o truncados. Nunca se inspecciona como respuesta final.
  2. **Abrir la maleta etiquetada (```` ```json ````):** Si el modelo usó un bloque cercado Markdown, revisamos esas cajas en orden.
  3. **Escáner de rayos X (`JSONDecoder.raw_decode`):** Si no hay bloques Markdown (o el primero era `bash`), escaneamos carácter por carácter buscando el primer `{` o `[` que cierre legalmente según la gramática JSON.
  4. **Control de pasaporte (`Schema Validation`):** Que sea JSON sintácticamente válido **no** significa que tenga las claves ni los tipos que tu herramienta necesita.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Por Qué Regex Falla y `raw_decode` Gana

### Visual Comparativo en Pizarra
```text
Intento ingenuo con Regex r"\{.*\}":
  Texto: 'Nota: ignora {user_id}. Resultado: {"msg": "cierra con }", "ok": true}'
          └────────────────────── match greedy ─────────────────────────────────┘
          💥 Captura desde "{user_id}" hasta el final -> JSON inválido.

Escáner con json.JSONDecoder().raw_decode(texto, idx):
  idx=13 -> '{user_id}'        -> JSONDecodeError -> avanza idx + 1
  idx=35 -> '{"msg": "cierra con }", "ok": true}' -> ✅ Entiende strings escapados!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA pregunta:** *"Profe, ¿y si simplemente cuento cuántas `{` abren y cuántas `}` cierran con un contador `+1 / -1`?"*
- **Respuesta del Profesor IA en Pizarra:** Escribe `{"comentario": "una llave suelta } dentro de un string"}`. Un contador ciego de llaves restaría `-1` dentro de las comillas y cortaría el JSON a la mitad. `raw_decode` usa el autómata léxico real de la librería estándar y sabe cuándo está dentro de un string o después de un `\"`.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `<think>` truncado por `max_tokens`** | `"<think>Voy a devolver {\"ok\": true} pero me quedé sin tokens..."` | No hay `</think>`. Todo desde `<think>` hasta el final se descarta -> Lanza `ValueError` (jamás extraer el borrador interno). |
| **2. Primitivos JSON válidos en prosa** | `"Tengo 42 resultados disponibles para ti"` | `json.loads("42")` devuelve `42` (`int`) sin error, pero **no** es un payload estructurado (`dict` o `list`). Debe ignorarse. |
| **3. Múltiples bloques Markdown** | Bloque 1: ```` ```bash curl ...``` ```` · Bloque 2: ```` ```json {"id": 7}``` ```` | Si fallas al primer bloque y te rindes, pierdes el JSON del segundo bloque. Hay que iterar todos los bloques cercados. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
¿Qué debe devolver `extract_json_from_reply(reply)` sobre esta respuesta exacta del modelo?

```text
<THINK>Probemos con {"candidato": 1}</THINK>
Ejemplo de comando:
```bash
echo "hola"
```
Salida final: {"candidato": 2, "nota": "llave extra }"}
```

- **A)** `{"candidato": 1}`
- **B)** Lanza `ValueError` porque el bloque Markdown `bash` no es JSON válido
- **C)** `{"candidato": 2, "nota": "llave extra }"}`
- **D)** Corrompe el string en `"llave extra "`

*(Respuesta correcta: **C**. Abre ahora `week_01_model_apis/ps_001_parse_model_json/starter.py` en Antigravity o VS Code y pasemos los 12 tests de rojo a verde).*
