# Cápsula 1 (20 min) — Despacho de Herramientas e Inspección Dinámica a JSON Schema

- **Semana:** 7 · `week_07_tool_specs`
- **Laboratorios:** `ps_021_dispatch_model_tool_call`, `ps_101_function_to_tool_spec`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: El Contrato Roto entre Python y el LLM

```text
Un ingeniero despliega un agente con 8 funciones Python. En staging todo corre; en producción explota:

💥 Fallo 1 (Despacho ciego con **kwargs — ps_021):
   handler = globals()[tool_call.name]
   handler(**json.loads(tool_call.arguments))
   ──► Modelo llama a "delete_all_users" (inyección) o envía arguments='{"limit": "diez"}' -> Crash 500!

💥 Fallo 2 (Schema escrito a mano desincronizado — ps_101):
   La firma Python cambió de `days: int` a `start_date: str, mode: Literal["fast", "full"] = "fast"`,
   pero el JSON Schema copiado a mano en el prompt seguía pidiendo `days`!
   ──► Modelo sigue enviando `{"days": 7}` y TODAS las llamadas fallan!
```

**Hoy aprendemos:** Construir un **dispatcher seguro basado en registro explícito (`Registry`)** (`ps_021`) y derivar **automáticamente el JSON Schema desde la firma tipada y docstring de Python** (`ps_101`) como única fuente de verdad (*Single Source of Truth*).

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: De Firma Python a Schema y de ToolCall a Resultado

```mermaid
flowchart LR
    FN["def buscar_orden(order_id: str, limit: int = 5)"] --> INSP["inspect.signature + get_type_hints + docstring"]
    INSP --> SPEC["JSON Schema estricto (required=['order_id'], additionalProperties=False)"]
    SPEC --> LLM["LLM emite ToolCall(id='call_1', name='buscar_orden', args_json)"]
    LLM --> DISP["Safe Dispatcher (Registry Lookup + Parse JSON + Call + ToolResult)"]
    DISP -->|"role='tool', tool_call_id='call_1'"| LLM
```

**Analogía de Sistemas:** Un **Tool Spec** es un contrato **OpenAPI / Protobuf** en miniatura entre tu código Python determinista y el LLM probabilístico. Nunca escribes un `.proto` diferente de tu servidor RPC a mano esperando que coincidan por fe: **generas el esquema desde el código tipado (`ps_101`)** y despachas toda llamada entrante pasando por una **aduana (`ps_021`)** que captura excepciones sin derribar el loop agéntico.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Inspección Paso a Paso y Debate con Sofía

### Visual en Pizarra
```text
Generando JSON Schema (ps_101):
  def refund_invoice(invoice_id: str, amount_cents: int, reason: Literal["dup", "fraud"] = "dup") -> dict:
      """Issue a partial or full refund for an invoice."""

  1) Parámetros SIN valor por defecto (sin `Parameter.empty`) -> `required = ["invoice_id", "amount_cents"]`
  2) `reason` TIENE default `"dup"` -> NO va en `required`, sí en `properties` con `"enum": ["dup", "fraud"]`
  3) Tipos Python -> JSON Schema:
       str -> "string" | int -> "integer" | float -> "number" | bool -> "boolean"
       list[T] -> {"type": "array", "items": ...} | Optional[T] / T | None -> nullable / no required
  4) Docstring -> `"description"` del tool + `"additionalProperties": False` por defecto!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si el LLM ya devolvió un diccionario JSON en `tool_call.arguments` y nuestra función `buscar_orden` lanza `ValueError` porque la orden no existe, ¿por qué el dispatcher de `ps_021` no deja que la excepción suba y aborte el programa en vez de envolverla dentro de un mensaje `tool_result`?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **En un agente, las excepciones de negocio son observaciones para el LLM, no crashes de proceso:** Si dejas subir `KeyError` o `ValueError`, matas toda la sesión del usuario tras haber gastado 5 turnos de tokens. El dispatcher captura fallos esperables, devuelve un payload serializado (`{"ok": false, "error": "..."}` asociado al `tool_call_id` exacto) para que el modelo pueda corregirse o informar al usuario con cortesía.
  2. **Solo `Registry` explícito (`allowlist`), nunca `globals()`:** Nunca busques nombres en el espacio global del módulo ni ejecutes métodos privados `_helper`; el registro solo expone funciones registradas explícitamente bajo su nombre público.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `bool` heredando de `int` en Python (`isinstance(True, int) == True`)** | Tool espera `int` y alguien/LLM manda `True`, o generador mapea `bool` tras `int` | Verificar **`bool` ANTES de `int`** tanto al generar esquema (`bool -> "boolean"`) como al validar argumentos de entrada (`True` NO es un entero válido!). |
| **2. JSON inválido o no-objeto en `arguments` (`ps_021`)** | `arguments = "{invalid"` o `arguments = "[1, 2, 3]"` (lista en vez de dict) | Capturar `json.JSONDecodeError` y validar que la raíz parseada sea `dict`; devolver error estructurado vinculado al `tool_call_id` sin invocar la función. |
| **3. Anotación `from __future__ import annotations` en tiempo de ejecución (`ps_101`)** | `param.annotation` es la cadena literal `"int \| None"` en lugar de objeto tipo real | Usar `typing.get_type_hints(fn)` (resuelto con el namespace real, soportando `X \| None` / `Union`) en vez de leer solo el string crudo de `inspect.Parameter.annotation`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu generador de contratos (`ps_101`) inspecciona la siguiente función Python:
```python
def create_ticket(
    customer_id: str,
    priority: Literal["low", "high"],
    tags: list[str] | None = None,
    dry_run: bool = False,
) -> dict[str, str]:
    """Create a new support ticket in the desk system."""
```
¿Cuál es la salida correcta del esquema `parameters`?

- **A)** `required = ["customer_id", "priority", "tags", "dry_run"]`, con `"dry_run": {"type": "integer"}`
- **B)** `required = ["customer_id", "priority"]`, `"priority"` con `"enum": ["low", "high"]`, `"tags"` como array nullable/opcional, `"dry_run": {"type": "boolean"}` y `"additionalProperties": False`
- **C)** `required = []` porque Python permite pasar todo posicionalmente
- **D)** `tags` con `"type": "object"` porque viene unido a `None`

*(Respuesta correcta: **B**. Abre ahora `week_07_tool_specs/ps_021_dispatch_model_tool_call/starter.py` y `week_07_tool_specs/ps_101_function_to_tool_spec/starter.py`).*
