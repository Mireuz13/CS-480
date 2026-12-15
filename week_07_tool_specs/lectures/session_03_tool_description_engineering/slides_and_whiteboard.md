# Cápsula 3 (20 min) — Ingeniería de Descripciones y Filtrado Dinámico del Toolset

- **Semana:** 7 · `week_07_tool_specs`
- **Laboratorios:** `ps_102_debug_tool_descriptions_routing`, `ps_103_dynamic_toolset_filtering`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: El Catálogo de 60 Herramientas que Se Sabotea Solo

```text
Escenario A — Descripciones Ambiguas (ps_102):
  Tool 1: `search_tickets`: description = "Search customer data and issues."
  Tool 2: `search_users`:   description = "Search customer records and profiles."
  Tool 3: `search_docs`:    description = "Search helpful customer guides and information."
  💥 Todas dicen "Search customer..." sin fronteras ni anti-ejemplos -> 40% de mal enrutamiento!

Escenario B — Tool Bloat + Privilegios Expuestos (ps_103):
  Le pasas al prompt 60 schemas (14,000 tokens de puro JSON en cada turno!).
  Además un usuario con rol "viewer" recibe en el schema la tool `delete_database`!
  💥 Latencia altísima, confusión entre tools parecidas y violación de mínimo privilegio!
```

**Hoy aprendemos:** Reescribir descripciones de herramientas con **disparadores positivos + límites negativos explícitos (*DO / DO NOT use when*)** (`ps_102`), y filtrar dinámicamente un catálogo grande hasta dejar solo las **Top-$K$ herramientas relevantes y autorizadas para el rol actual** (`ps_103`).

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Anatomía de una Descripción A prueba de Colisiones + Tool Filter

```mermaid
flowchart LR
    ALL["Catálogo de 60 Tools"] --> AUTH{"1. RBAC / Allowlist de Rol"}
    AUTH -->|"Descarga tools prohibidas primero"| SAFE["Tools Autorizadas"]
    SAFE --> FILTER["2. Scorer Híbrido (query vs desc + tags + pin core tools)"]
    FILTER --> BUDGET["3. Corte Top-K & Presupuesto de Tokens"]
    BUDGET --> SPEC["Toolset Mínimo (4-6 specs nítidas)"]
```

**Analogía de Sistemas:** Entregarle 60 herramientas indistinguibles al LLM en cada turno es como poner **60 botones rojos etiquetados "Procesar"** en una cabina de avión. Primero **bloqueas la tapa de los botones no autorizados** según tu rango (RBAC, `ps_103`), dejas visibles solo los 5 botones necesarios para esa fase del vuelo, y a cada botón le pones una etiqueta inequívoca con **cuándo SÍ y cuándo NO pulsarlo** (`ps_102`).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Antes vs. Después en Descripciones y Debate con Sofía

### Visual en Pizarra (`ps_102`)
```text
❌ ANTES (Solapamiento letal — falla silenciosa en routing):
   refund_payment: "Handle customer payment requests."
   update_card:    "Handle customer billing payment updates."
   get_invoice:    "Get billing information for customer."

✅ DESPUÉS (Contrato contrastivo — uso positivo + exclusión explícita + inputs clave):
   refund_payment: "Issue a monetary refund for an ALREADY settled charge_id.
                    Use when customer requests money back. DO NOT use to update cards or download PDFs."
   update_card:    "Replace the stored payment card token for future billing cycles.
                    DO NOT use for refunds or viewing past invoices."
   get_invoice:    "Fetch read-only invoice status and itemized line totals by invoice_id.
                    DO NOT use to modify charges or card details."
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si `ps_103` filtra el toolset dinámicamente para ahorrar tokens y confusiones, ¿qué pasa si la consulta menciona `paso 1` ('busca mi factura') pero la herramienta de `paso 2` ('reembolsar') quedó fuera en el filtro inicial? Y en `ps_102`, ¿por qué incluir cláusulas negativas (`DO NOT use when`) si el nombre de la función ya lo dice?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Tools núcleo siempre activas (*Pinned Core*) + Re-evaluación por turno (`ps_103`):** En agentes multi-turno no congelas el filtro para toda la conversación; re-filtras en cada turno combinando el estado actual o mantienes un pequeño conjunto **`pinned_tools`** (ej. `search_kb` o herramientas de lectura base) siempre dentro del presupuesto, filtrando primero **siempre** por permisos/RBAC antes de puntuar relevancia.
  2. **Por qué los nombres no bastan sin límites negativos (`ps_102`):** Cuando dos tools coexisten (`cancel_subscription` vs `pause_subscription` vs `refund_invoice`), un usuario dice `"cancela mi último cobro"`. Sin límites negativos explícitos que aclaren `cancel_subscription` = detener renovaciones futuras vs `refund_invoice` = devolver cobro pasado, el modelo acierta como tirar una moneda.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Filtrar por relevancia ANTES de validar permisos (`ps_103`)** | Usuario rol `"viewer"` consulta `"borra el usuario test"`; `delete_user` empata en el Top-1 por palabras clave | **RBAC va ANTES que el ranking semántico:** descartar primero cualquier tool no permitida para el rol/tenant actual para que nunca entre en el prompt ni como distractor. |
| **2. Presupuesto de tokens menor al bloque `pinned_tools` (`ps_103`)** | 3 `pinned_tools` consumen `900` tokens y `max_schema_tokens = 800` | Aplicar recorte determinista o priorizar/lanzar error explícito sin exceder jamás el presupuesto duro de tokens ni romper el orden estable. |
| **3. Bug silencioso de descripción copiada o invertida en `ps_102` (`debug`)** | Alguien copió el docstring de `refund_invoice` dentro de `cancel_subscription`, invirtiendo el enrutamiento | Auditar una matriz de pares `(query_prueba -> expected_tool)` determinista sobre `description` + `examples` para detectar colisiones y descripciones cruzadas antes de desplegar. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Un sistema con 40 tools ejecuta `filter_toolset(query="elimina este registro y muéstrame mi perfil", user_role="readonly", budget_tokens=400)`:
- `get_profile`: role=`"readonly"`, cost=`150` tokens, score=`0.91`
- `delete_record`: role=`"admin"`, cost=`180` tokens, score=`0.96` (¡más parecido léxicamente a "elimina"!)
- `list_audit`: role=`"readonly"`, cost=`200` tokens, score=`0.65`
- `search_docs`: role=`"readonly"`, cost=`160` tokens, score=`0.20` (`pinned=True`)

¿Qué tools exactas deben llegar al modelo respetando RBAC, `pinned` y presupuesto `<= 400` tokens?

- **A)** `[delete_record (180), get_profile (150)]` = `330` tokens porque tienen mayor relevancia
- **B)** `[search_docs (160, pinned), get_profile (150)]` = `310` tokens (`delete_record` queda bloqueada desde el inicio por rol `"admin"`, y `list_audit` no cabe porque `310 + 200 = 510 > 400`)
- **C)** `[get_profile, list_audit, search_docs]` aunque sume `510` tokens
- **D)** Lista vacía porque `"readonly"` no tiene permiso para `delete_record`

*(Respuesta correcta: **B**. Abre ahora `week_07_tool_specs/ps_102_debug_tool_descriptions_routing/starter.py` y `week_07_tool_specs/ps_103_dynamic_toolset_filtering/starter.py`).*
