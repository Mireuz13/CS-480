# Cápsula 1 (20 min) — Retrieval como Herramienta del Agente y Multi-Query RAG-Fusion

- **Semana:** 6 · `week_06_agentic_graph_rag`
- **Laboratorios:** `ps_078_retrieval_as_agent_tool`, `ps_118_multi_query_rag_fusion`, `ps_119_validate_model_metadata_filter`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: Por qué el RAG de 1 Sola Bala Falla en Producción

```text
Consulta de usuario:
  "¿Por qué el servicio Billing rechazó facturas en enero y qué cambió en v3.2?"

❌ RAG clásico (1 disparo automático):
   vector_search(query) -> trae solo 3 chunks sobre "Billing" de diciembre.
   El LLM no puede pedir otra búsqueda ni usar vocabulario alternativo!
   ──► Alucina o responde a medias.

❌ Filtro generado sin validar (ps_119):
   LLM emite filter = {"tenant_id": "acme", "year": {"$gt": "2024"}}
   o peor: filter = {"owner": "admin_secret"} (inyección / campo inexistente!)
   ──► Error críptico de Chroma/Qdrant o fuga silenciosa entre tenants! 💥
```

**Hoy aprendemos:** Convertir la recuperación en una **herramienta controlada del agente**, expandir consultas con **RAG-Fusion** sin perder precisión, y **sanitizar cualquier filtro que escriba el modelo** antes de tocar la base de datos.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Bucle Tool-Use de Búsqueda + Multi-Query RRF

```mermaid
flowchart LR
    Q["Pregunta usuario"] --> R["Multi-Query Generator (3-4 ángulos)"]
    R --> Q1["Subquery A"] & Q2["Subquery B"] & Q3["Subquery C"]
    Q1 & Q2 & Q3 --> F["Reciprocal Rank Fusion (1/(k + rank))"]
    F --> A["Agente analiza huecos"]
    A -- "¿Falta v3.2?" --> T["Llama search_docs(query, validated_filter)"]
    T --> V["Filter Validator (allowlist + tenant lock)"]
    V --> DB["Motor de Búsqueda"] --> A
    A -- "Evidencia completa" --> OUT["Respuesta final citada"]
```

**Analogía de Sistemas:** Un ingeniero on-call no hace un único `grep` gigante en `/var/log` y se rinde. Prueba 3 sinónimos (`OOM`, `killed`, `137`), combina los archivos que salen arriba en varios `grep` (**RAG-Fusion**), y si descubre otro servicio implicado lanza una **segunda consulta dirigida** (`ps_078`), siempre dentro de su propia cuenta de tenant (`ps_119`).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica en Pizarra y Debate con Sofía

### Traza Paso a Paso en Pizarra
```text
1) RAG-Fusion (k=60, 3 variantes q0=original, q1, q2):
   Ranking q0: [d_billing(1), d_misc(2)]
   Ranking q1: [d_v32(1),     d_billing(2)]
   Ranking q2: [d_billing(1), d_v32(2)]
   Score RRF(d_billing) = 1/61 + 1/62 + 1/61 = 0.0489 ✅ (Gana por consenso!)
   Score RRF(d_v32)     = 0    + 1/61 + 1/62 = 0.0325 ✅ (Sube al Top-2!)

2) Validación de Filtro Escrito por el Modelo (ps_119):
   LLM genera: {"tenant": "otro_cliente", "year": {"$gte": 2024}, "secret_flag": True}
   Validator (allowlist={"year", "domain"}, locked_tenant="acme"):
     - Rechaza "secret_flag" (campo prohibido/inexistente) y operadores no permitidos
     - Sobrescribe/inyecta SIEMPRE tenant=="acme" desde el token de sesión!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si le doy al agente el parámetro `filter` dentro de la herramienta `search_docs` para que él mismo elija cuándo buscar por `year` o `domain`, ¿no basta con decirle en el system prompt 'nunca pongas otro tenant' en vez de escribir un validador en código?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Un prompt no es una frontera de seguridad (*Prompt != Policy*):** Ante una consulta ambigua o una inyección indirecta escondida en un documento, el modelo puede emitir `{"tenant": "competitor"}` o un operador inválido como `{"year": {"$ne": null}}`. La validación determinista en Python (**allowlist de campos, tipos, operadores y bloqueo del `tenant_id` desde sesión autenticada**) garantiza 0 fugas y 0 crashes de BD.
  2. **Por qué `RAG-Fusion` supera al promedio de embeddings:** Promediar vectores de 4 subconsultas aplasta direcciones opuestas en un vector borroso; fusionar rankings discretos con **RRF (`1/(k + rank)`)** premia documentos consistentes entre múltiples ángulos sin depender de escalas de score.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Bucle agéntico infinito buscando lo mismo (`ps_078`)** | El agente emite 6 veces `search_docs("timeout billing")` porque no encontró el dato | Limitar pasos (`max_calls`), detectar **consultas repetidas normalizadas** con caché/rechazo explícito y forzar reformulación o abstención. |
| **2. Degradación en `RAG-Fusion` cuando el generador inventa variantes vacías o pierde la query original (`ps_118`)** | LLM devuelve `["   ", "algo"]` desplazando a la consulta literal del usuario | Garantizar que la **query original siempre ocupe la posición 0**, deduplicar variantes normalizadas y fusionar con `rank_1based` sobre resultados reales. |
| **3. LLM intenta anular `tenant_id` o pasa `"2025"` (`str`) en campo numérico (`year: int`) (`ps_119`)** | Modelo envía `{"tenant_id": "evil", "year": "2024", "unknown": 1}` | **Nunca confiar en `tenant_id` del modelo** (ignorar o rechazar si difiere del contexto autenticado), rechazar campos fuera del esquema (`allowlist`) y validar/coercer o lanzar error estructurado por tipos inválidos. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Un usuario autenticado como `tenant="acme"` pregunta sobre facturas de 2024. El modelo invoca la tool `search_docs` con:
`raw_filter = {"tenant": "beta", "year": 2024, "secret_tier": "vip"}`
y la configuración del sistema fija `allowed_fields={"year", "domain"}` con operadores permitidos `{"eq", "gte", "lte"}`.

¿Qué debe hacer el validador (`ps_119`) antes de ejecutar la búsqueda?

- **A)** Aceptar el filtro tal cual porque es JSON válido y pasarlo directo al motor vectorial
- **B)** Eliminar solo `"secret_tier"` y buscar en `tenant="beta"` porque fue el parámetro explícito del LLM
- **C)** Rechazar o bloquear el campo no permitido `"secret_tier"` y la anulación `"tenant": "beta"`, aplicando exclusivamente campos permitidos validados con `tenant="acme"` forzado desde la sesión
- **D)** Convertir todo el diccionario en texto plano y sumarlo a la consulta de BM25

*(Respuesta correcta: **C**. Abre ahora `week_06_agentic_graph_rag/ps_078_retrieval_as_agent_tool/starter.py`, `ps_118_multi_query_rag_fusion/starter.py` y `ps_119_validate_model_metadata_filter/starter.py`).*
