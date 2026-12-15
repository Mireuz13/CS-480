# Cápsula 2 (20 min) — Frenos de Presupuesto en Dólares y Aprobación Humana (HITL)

- **Semana:** 9 · `week_09_agent_loop`
- **Laboratorios:** `ps_049_dollar_budget_loop_guard`, `ps_057_human_approval_before_delete`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: La Factura de \$4,200 en Fin de Semana y el `rm -rf` Autónomo

```text
Incidente 1 — Loop con Tarjeta Ilimitada (ps_049):
  El guard solo cuenta pasos (`max_steps = 30`), NO dinero ni tokens!
  Un tool call devolvió un log gigante de 80,000 tokens en cada iteración * 25 pasos = 2,000,000 tokens!
  Y otro bug revisa el presupuesto DESPUÉS de llamar al modelo -> gasta dinero por encima del límite! 💥

Incidente 2 — Destrucción Silenciosa (ps_057):
  Usuario escribe: "Limpia los archivos viejos de temp y revisa prod."
  El agente llama directamente a `delete_file("prod/ledger.db")` sin pedir confirmación humana! 💥
```

**Hoy aprendemos:** Contabilizar costos con precisión **pre-vuelo + acumulada** deteniendo el bucle dentro de `max_budget_usd` (`ps_049`), e interceptar toda operación destructiva mediante **puerta Human-in-the-Loop (HITL)** antes de ejecutarla (`ps_057`).

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Contabilidad de Costos Pre-Flight y Puerta HITL

```mermaid
flowchart TB
    START["Inicio iteración t"] --> COST{"¿spent_usd + estimated_next_call_usd > max_budget_usd?"}
    COST -- "Sí (Pre-flight Stop!)" --> ABORT["Freno limpio: budget_exhausted (NUNCA excede max_budget_usd!)"]
    COST -- "No" --> LLM["Llama LLM -> suma input/cached/output USD exactos"]
    LLM --> TOOL{"¿La tool es destructiva (risk >= HIGH)?"}
    TOOL -- "No (read-only)" --> EXEC["Ejecuta directo"]
    TOOL -- "Sí (delete / drop / transfer)" --> HITL{"Aprobación humana explícita"}
    HITL -- "Approved" --> EXEC
    HITL -- "Denied / Timeout" --> DENY["Bloquea efecto + devuelve ToolResult('rejected_by_human') al agente"]
```

**Analogía de Sistemas:**
- El **Dollar Budget Guard (`ps_049`)** es como un **medidor de prepago eléctrico** que verifica saldo disponible *antes* de encender un horno de 10 kW (**pre-flight estimate** + contabilidad por token input/cached/output real tras la llamada), cortando antes de endeudarte.
- El **HITL Approval Gate (`ps_057`)** es la **doble llave nuclear** (*Two-Person Rule*) para acciones irreversibles: leer el radar es automático (`safe`), pero girar la llave de borrado exige confirmación humana explícita ligada a los **argumentos exactos** de esa acción!

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Trampas Contables y Debate con Mateo

### Visual en Pizarra
```text
1) Tarifa real por tokens (ps_049 — diferenciando input vs cached vs output!):
   cost_usd = (uncached_input * price_in + cached_input * price_cached + output * price_out) / 1_000_000
   + tool_cost_usd
   🚨 Cuidado con aritmética flotante o chequeo post-llamada:
      - Presupuesto = $0.10. Llevas gastado $0.085.
      - Estimación mínima del siguiente turno (context_tokens + reserved_max_output) = $0.025!
      - $0.085 + $0.025 = $0.110 > $0.10 ──► FRENO ANTES de enviar el request al proveedor! ✅

2) Tampering / Replay Attack en HITL (ps_057):
   - Humano aprobó `delete_file(path="tmp/old.log")` -> token/firma ligada a `(tool_name, args_hash)`!
   - ❌ Bug ingenuo: guardar solo `approved_tool = "delete_file"`: el LLM cambia `path` a `"prod/db.sqlite"` y pasa! 💥
   - ✅ Verificar que la aprobación coincida con `(tool_name, canonical_args)` exactos y sea de un solo uso!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si detengo al agente ANTES de llamar al modelo porque `spent + est_next > max_budget`, ¿no estoy desperdiciando los últimos `\$0.015` que todavía le quedaban en el presupuesto? ¡Y en HITL (`ps_057`), si el humano rechaza un `delete_file`, debería abortar todo el programa o dejar que el agente continúe?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué frenar *pre-flight* protege tu SLA financiero:** En producción nunca sabes de antemano si el modelo generará 50 o 2,000 tokens de salida si no reservas al menos el piso mínimo/esperado del request. Si tienes `\$0.015` y el prompt de entrada ya vale `\$0.020` de prefill, ¡enviar la llamada garantiza rebasar `max_budget`! El contrato de un *hard budget guard* es **`total_spent <= max_budget`** estricto (100% acotado).
  2. **Por qué devolver `"rejected_by_human"` al loop suele ser superior a abortar:** Si el humano dice *"No borres `prod.log`, mejor borra solo `debug.tmp`"*, devolver al agente la observación `"Action rejected by human approver: No borres prod.log"` le permite adaptarse en el turno siguiente y terminar limpiamente lo que el usuario sí quería!

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `cached_tokens > input_tokens` o costos negativos (`ps_049`)** | Payload corrupto o mal calibrado reporta `cached_tokens=500, prompt_tokens=300` o `price < 0` | Validar invariantes de uso (`0 <= cached <= prompt`, valores finitos no negativos) lanzando `ValueError` antes de facturar cantidades absurdas. |
| **2. Límite `max_budget_usd = 0.0` o primera llamada excede el presupuesto (`ps_049`)** | `budget = 0.01`, prompt inicial ya estima `0.03` de costo base | Cortar en paso `0` (`calls_made == 0, total_spent == 0.0`, `stop_reason="budget_exceeded_preflight"`) sin gastar ni un centavo. |
| **3. Aprobación HITL reutilizada con argumentos distintos (`ps_057`)** | Humano aprueba `delete_file("a.tmp")`; siguiente llamada pide `delete_file("prod.db")` | Vincular cada aprobación explícitamente al par **`(tool_name, canonical_args_hash)`** (y consumir aprobación tras usarse si `one_shot=True`), exigiendo nueva confirmación. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes presupuesto estricto **`max_budget_usd = 0.050`**.
- Turno 1 gastó realmente **`$0.036`** (`total_spent = 0.036`).
- Antes de lanzar el Turno 2, la llamada al modelo con el historial acumulado se estima en **`$0.018`** mínimos (prefill + mínimo de salida).
- Además, si llegara a ejecutarse `delete_table("temp_sessions")`, el aprobador humano devuelve `False` (*denegado*).

¿Qué debe ocurrir exactamente en este orden?

- **A)** El Turno 2 se ejecuta (llevando el gasto a `$0.054 > 0.050`) y luego se detiene
- **B)** En `ps_049`, el Turno 2 es **bloqueado *pre-flight*** porque `0.036 + 0.018 = 0.054 > 0.050`, manteniendo `total_spent == 0.036 <= 0.050`; y en `ps_057`, si una operación destructiva fuera denegada por el humano, **no se ejecuta el handler** y se reporta el rechazo como observación al agente
- **C)** Se ignora el costo de los tokens cacheados poniendo `cost = 0` siempre
- **D)** El humano solo necesita aprobar herramientas cuyo nombre contenga `"drop"` pero nunca `"delete"`

*(Respuesta correcta: **B**. Abre ahora `week_09_agent_loop/ps_049_dollar_budget_loop_guard/starter.py` y `week_09_agent_loop/ps_057_human_approval_before_delete/starter.py`).*
