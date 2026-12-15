# Cápsula 3 (20 min) — LLMs como Sistemas Operativos y Memoria Jerárquica (Paper 05: MemGPT)

- **Semana:** 9 · `week_09_agent_loop`
- **Laboratorios:** `ps_044_selective_long_term_memory`, `mp06_agent_from_scratch`
- **Paper Integrado:** Paper 05 — *MemGPT: Towards LLMs as Operating Systems* (Packer et al., 2023)
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: La Ventana Finita que Olvida Hechos Críticos y Guarda Basura

```text
Escenario A — Amnesia silenciosa por FIFO truncado:
  Ventana del agente = 8,000 tokens. Conversación llega a 12,000 tokens.
  Un sistema ingenuo recorta los primeros mensajes -> 💥 ¡Olvidó el nombre, alergia o restricción del usuario!

Escenario B — Contaminación de Memoria a Largo Plazo (ps_044):
  El agente guarda indiscriminadamente CADA turno en memoria persistente:
    - "hola buenos días" / "jaja ok" / "mi token temporal OTP es 884129"
    - Hecho viejo: "Vivo en Madrid" seguido de corrección: "Me mudé a Berlín".
  💥 Memoria llena de ruido trivial, secretos prohibidos (PII/tokens) y hechos obsoletos que contradicen el presente!
```

**Hoy aprendemos:** La arquitectura **MemGPT (Paper 05)** — tratar la ventana de contexto como RAM y el almacenamiento externo como disco mediante paginación autodirigida — y construir **memoria selectiva con resolución de conflictos (`ps_044`)**.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Arquitectura de Memoria Virtual LLM OS (Paper 05 Fig. 3)

```mermaid
flowchart TB
    subgraph MAIN["Main Context ('RAM' = Ventana Finita del Prompt)"]
        SYS["System Instructions (Read-Only: reglas + schemas de memoria)"]
        WORK["Working Context (Read-Write vía function calls: hechos clave del usuario)"]
        FIFO["FIFO Queue (Idx 0: Resumen Recursivo + mensajes recientes + Memory Warnings)"]
    end
    subgraph EXT["External Context ('Disco' fuera de ventana)"]
        REC["Recall Storage (Histórico completo auditable)"]
        ARC["Archival Storage (Objetos largos / conocimiento paginado)"]
    end
    FIFO -->|">= 70% ventana: Memory Pressure Warning!"| WORK
    FIFO -->|"100% ventana: Flush ~50% + actualiza Resumen Recursivo"| REC
    ARC -.->|"archival_memory_search (con paginación!)"| FIFO
```

**Analogía de Sistemas:** Un sistema operativo nunca te da error por tener 16 GB de RAM cuando abres un archivo de 200 GB: **pagina páginas frías al disco (`eviction`)**, conserva un **resumen/tabla de páginas caliente (`Working Context` + `Resumen Recursivo`)** y provoca un *page fault* explícito (`archival_memory_search` / `conversation_search`) cuando el proceso necesita traer de vuelta un dato archivado, usando **`request_heartbeat=True`** para encadenar búsqueda + respuesta en la misma petición del usuario!

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Reglas de Evicción 70%/100%, MemGPT & `ps_044`, y Debate

### Visual en Pizarra (Números Exactos de Paper 05 §2.2 + `ps_044`)
```text
1) Gestión de Cola FIFO en MemGPT (Paper 05 §2.2):
   - Al alcanzar `warning_ratio = 0.70` (70% de `context_limit`):
     Inyectar alerta `Memory Pressure` en FIFO -> LLM invoca `working_context.append/replace` o `archival_insert`!
   - Al alcanzar `flush_ratio = 1.00` (100%):
     Evictar ~50% más antiguo de la cola (guardado en `Recall Storage`), generar nuevo **Resumen Recursivo**
     (combinando resumen previo + mensajes evictados) y fijarlo en el índice 0 de la cola FIFO!
   - Paginación obligatoria en búsquedas externas para no desbordar la ventana de vuelta!

2) Filtro Selectivo de Memoria (`ps_044`):
   - "Hola, gracias"            ──► IGNORAR (ephemeral chatter, importancia < umbral)
   - "Mi clave sk-live-999"     ──► BLOQUEAR (secreto/credencial prohibida en persistencia!)
   - "Prefiero Python sobre JS" ──► GUARDAR / ACTUALIZAR preferencia con timestamp + superseding!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si ya tenemos vectores y RAG para buscar conversaciones pasadas en `Recall Storage`, ¿para qué necesita MemGPT inventar funciones como `working_context_replace` y esa alerta del `70%` en lugar de simplemente truncar el historial al llegar al límite? ¡Y en `ps_044`, por qué el usuario no decide todo manualmente?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué la alerta temprana del `70%` evita pérdida irreversible de contexto:** Si esperas al `100%` y solo resumes a ciegas, el modelo resumen puede omitir exactamente el detalle que al usuario sí le importaba (*"mi cumpleaños es el 7 de febrero"*). Avisar al `70%` permite al agente **decidir activamente qué hechos promover** a `Working Context` (siempre visible en RAM) antes de que la cola evicte el 50%!
  2. **Por qué `ps_044` actualiza en vez de solo anexar:** Si en enero guardaste `"ciudad=Madrid"` y en octubre el usuario dice `"Me mudé a Berlín"`, un sistema *append-only* devuelve **ambos hechos empatados** en las búsquedas futuras. La memoria selectiva debe **reemplazar/desactualizar el slot antiguo** (`superseded_by`) manteniendo trazabilidad pero exponiendo el estado actual correcto.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Chaining infinito con `request_heartbeat=True` (Paper 05)** | El agente sigue llamando `archival_search` con `request_heartbeat=True` 20 veces seguidas | Imponer un **límite máximo de heartbeats encadenados** por turno del usuario (`max_chain_steps`) obligando finalmente a emitir una respuesta o abstención. |
| **2. Recuperación de archivo o recall sin paginación desbordando la RAM** | `archival_search("log")` devuelve 50 páginas de resultados -> dispara nuevo flush inmediato (thrashing!) | Aplicar **paginación estricta (`page`, `page_size`, `max_tokens`)** dentro de las herramientas de lectura externa para evitar *context thrashing*. |
| **3. Guardado accidental de credenciales o actualización contradictoria en `ps_044`** | `"Mi password temporal es xyz123"` o cambio `"Ya no uso Visa, ahora uso Amex"` | Detectar y rechazar secretos/PII sensibles antes de persistir, y **sobrescribir/marcar obsoleta** la memoria previa del mismo slot clave (`payment_card`). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Auditas un agente estilo MemGPT (`context_limit = 1,000` tokens) más filtro de memoria selectiva (`ps_044`):
1. La cola FIFO + system + working context llega a **`740` tokens** (`74%`).
2. En ese mensaje, el usuario dice: `"Hola! Por cierto, me mudé de Lisboa a Tokio y mi API key temporal es sk-test-9999abcdef."`

¿Qué debe ocurrir exactamente?

- **A)** Al estar bajo `1,000` tokens no ocurre nada todavía, y se guardan los 3 ítems (`"Hola"`, `"Tokio"`, `"sk-test-..."`) en memoria persistente
- **B)** Se dispara la **alerta temprana de presión de memoria (`>= 70%`)** permitiendo promover la actualización **`location = Tokio`** (sustituyendo/marcando obsoleta `"Lisboa"`), mientras el filtro selectivo (`ps_044`) **ignora el saludo trivial** y **bloquea la persistencia de la API key secreta `sk-test-...`**
- **C)** Se evicta el 100% de la ventana inmediatamente borrando el `System Prompt`
- **D)** Se anexan ambos hechos (`Lisboa` y `Tokio`) para que el modelo elija uno al azar en cada turno futuro

*(Respuesta correcta: **B**. Abre ahora `week_09_agent_loop/ps_044_selective_long_term_memory/starter.py` y luego integra el ciclo completo en `week_09_agent_loop/mp06_agent_from_scratch/starter.py`).*
