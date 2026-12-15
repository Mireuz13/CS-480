# Cápsula 2 (20 min) — Rechazo de Argumentos Alucinados y Enrutamiento Preciso

- **Semana:** 7 · `week_07_tool_specs`
- **Laboratorios:** `ps_022_refuse_hallucinated_tool_args`, `ps_025_route_question_to_tool`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: Coerción Silenciosa y Enrutamiento Desbocado

```text
Escenario 1 — Argumentos Alucinados (ps_022):
  Tool spec pide: `days: int (1..30)`, `currency: Literal["USD", "EUR"]`, SIN campo `discount`.
  El modelo inventa: `{"days": "7", "currency": "MXN", "discount": 50, "force_override": True}`
  💥 Si tu servidor usa coerción laxa o ignora claves extra: ejecuta un reembolso falso o falla en DB!

Escenario 2 — Routing Ingenuo (ps_025):
  Usuario pregunta: "¿Cuál es la capital de Japón?" o "Hazme dos acciones: busca mi orden Y cancela mi suscripción."
  💥 Un router que SIEMPRE elige una sola herramienta fuerza una búsqueda en billing para Tokio!
```

**Hoy aprendemos:** Levantar una **frontera de validación estricta** que rechace sin piedad campos extra, enums inventados y tipos disfrazados (`ps_022`), y construir un **router calibrado** capaz de escoger la herramienta correcta, múltiples herramientas, o responder **directo sin herramienta** (`ps_025`).

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Aduana Estricta vs. Enrutamiento con Salida Directa

```mermaid
flowchart TB
    Q["Pregunta usuario"] --> R{"Router calibrado (ps_025)"}
    R -- "Confianza < umbral o fuera de dominio" --> NO["NO_TOOL (respuesta directa / aclaración)"]
    R -- "Herramienta(s) adecuada(s)" --> TC["ToolCall con args JSON"]
    TC --> VAL{"Validador Estricto (ps_022)"}
    VAL -- "Clave desconocida / fuera enum / tipo falso / fuera rango" --> REF["RECHAZAR antes de ejecutar + explicar motivo"]
    VAL -- "100% conforme al contrato" --> EXEC["Ejecutar handler con seguridad"]
```

**Analogía de Sistemas:** El validador (`ps_022`) es un **WAF / Pydantic `extra='forbid'`** estricto en la puerta de una API bancaria: si alguien envía un parámetro no documentado `"force_override": true`, **no lo ignoras en silencio ni intentas "adivinar"** que quiso decir — **rechazas la petición entera** antes de tocar la base de datos.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Trampas de Validación/Routing y Debate con Mateo

### Visual Comparativo en Pizarra
```text
1) 4 Tipos de Argumentos Alucinados bloqueados en ps_022:
   - Extra unknown key : {"order_id": "O-1", "skip_audit": True}   ──► REJECT ("unknown_argument")
   - Fake enum value   : {"status": "URGENT_VIP"} (allowed: open, closed) ──► REJECT ("invalid_enum")
   - Type impersonation: {"limit": True} (bool es subclase de int!) o {"limit": "5"} ──► REJECT
   - Missing required  : {} sin "order_id" o None en campo non-nullable ──► REJECT ("missing_required")

2) Matriz de Decisión de Routing en ps_025:
   - "Busca la factura F-102"         -> tool="lookup_invoice" ✅
   - "¿Qué hora es en Marte?"         -> tool=None ("no_tool_needed" / "out_of_scope") ✅
   - Score top1=0.42 vs top2=0.40     -> margen insuficiente -> abstener / pedir aclaración ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si el LLM envió `"limit": "10"` como string o incluyó un campo inofensivo inventado `"notes": "urgent"`, ¿no es mejor UX aceptar `"10"` convirtiéndolo con `int("10")` y simplemente ignorar `"notes"` en lugar de rechazar la llamada entera?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué ignorar claves desconocidas es peligrosísimo (*Silent Drop Trap*):** Imagina que el modelo quiso pasar `"currency": "EUR"` pero escribió mal `"curreny": "EUR"` cuando `currency` tenía default `"USD"`. Si ignoras claves extra en silencio, ¡el sistema cobra en **USD** en lugar de **EUR** sin lanzar un solo error! Con `extra="forbid"`, capturas el bug al instante.
  2. **Por qué la coerción laxa es peligrosa en `strict=True`:** Convertir `True -> 1`, `"true" -> True` o `3.9 -> 3` oculta errores de comprensión del esquema y provoca corrupción financiera/de permisos. Solo acepta exactamente el tipo declarado en el contrato (`int` sin `bool`, `float`/`int` explícito para `number`).

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `bool` pasando `isinstance(x, int)` y `float` `NaN`/`Inf` (`ps_022`)** | `limit=True`, `limit=False`, o `temperature=float("nan")` | Bloquear explícitamente `isinstance(val, bool)` cuando se espera `int` o `float`, y rechazar `not math.isfinite(val)` en números. |
| **2. String con espacio vacío pasando chequeo `is not None` (`ps_022`)** | `order_id=""` o `"   "` en un campo `min_length=1` / identificador requerido | Verificar longitud tras `.strip()` (o `minLength`/`pattern`), evitando búsquedas vacías que matchean todo. |
| **3. Forzar una herramienta cuando la consulta NO necesita tool (`ps_025`)** | `"Explica qué significa HTTP 429"` o empates ambiguos entre dos tools | Si ningún candidato supera `min_confidence` o existe empate ambiguo sin señal clara, el router **debe elegir `None` (no usar herramienta)** o devolver múltiples rutas válidas si la tarea es compuesta. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
El esquema de `process_refund` exige:
- `invoice_id: str` (obligatorio, no vacío)
- `amount_cents: int` (obligatorio, `1 <= amount_cents <= 50000`)
- `reason: Literal["duplicate", "service_outage"] = "duplicate"` (`additionalProperties: False`)

El LLM genera: `args = {"invoice_id": "INV-9", "amount_cents": True, "reazon": "service_outage"}`.
¿Qué debe dictaminar el validador estricto (`ps_022`)?

- **A)** Aceptarlo convirtiendo `True -> 1` centavo e ignorando `"reazon"` usando el default `"duplicate"`
- **B)** Aceptarlo porque `isinstance(True, int)` evalúa a `True` en Python
- **C)** **Rechazar la llamada completa antes de ejecutar** reportando tanto el tipo inválido en `amount_cents` (`bool` en lugar de `int`) como la clave alucinada desconocida `"reazon"`
- **D)** Corregir ortográficamente `"reazon"` a `"reason"` en silencio

*(Respuesta correcta: **C**. Abre ahora `week_07_tool_specs/ps_022_refuse_hallucinated_tool_args/starter.py` y `week_07_tool_specs/ps_025_route_question_to_tool/starter.py`).*
