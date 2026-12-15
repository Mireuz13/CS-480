# Cápsula OpenMAIC (20 min): Query Rewriting y Pre-Filtrado por Metadatos antes del Ranking

- **Curso:** CS-480 · **Semana 4 (`week_04_advanced_retrieval`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un índice vectorial falla en silencio cuando la consulta del usuario usa jerga distinta al corpus o pide un subconjunto acotado (`tenant`, `año`, `servicio`); la solución de producción combina búsqueda semántica/léxica consciente del dominio, **Query Rewriting** antes del embedding y **Pre-Filtering** estricto de metadatos antes de calcular Top-K.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_04_advanced_retrieval/ps_072_semantic_vs_lexical_search/starter.py`, `ps_075_rewrite_query_before_search/starter.py` y `ps_076_metadata_pre_filtering/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo local (1 solo cliente, lenguaje de manual, 20 docs):
  query = "error al pagar"  ──► Top-3 devuelve chunks relevantes ✅

En producción (100k docs multi-tenant, tickets con jerga, filtros por año/plan):
  1) Sin distinguir semántica vs. léxica (`ps_072`):
     "la app se congela al cobrar" vs. "ERR_GATEWAY_504"
     ──► 💥 BM25 falla en la paráfrasis; Denso puro confunde "504" con "502"!

  2) Sin Query Rewriting (`ps_075`):
     Usuario pregunta: "¿Por qué me rebotó el cobro ayer?"
     Corpus técnico dice: "Política de contracargos e idempotencia HTTP 402"
     ──► 💥 Distancia semántica alta: la query conversacional nunca toca el vocabulario del corpus!

  3) Post-Filtering en vez de Pre-Filtering (`ps_076`):
     Global Top-5: [docA(2022), docB(2023), docC(2021), docD(2022), docE(2023)]
     Luego aplicas filtro `year == 2025` sobre esos 5 resultados
     ──► 💥 Resultado final: `[]` (0 documentos!), aunque había 40 docs de 2025 en el índice!
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar dos embudos lado a lado:
  - **Embudo Roto (Post-Filtering):** `Corpus (100k) -> Top-K Global (5) -> Filtro (year=2025) -> 0 docs 💥`.
  - **Embudo Blindado (Pre-Filtering):** `Corpus (100k) -> Filtro Metadatos (year=2025: 40 docs) -> Query Rewrite -> Ranking Top-K (5) ✅`.
- Tachar `"Buscar el texto crudo del chat"` y escribir encima: **"Traducir Jerga -> Filtrar Universo -> Rankear"**.

### Guion de Voz (Profesor IA)
> "Muchos equipos creen que su modelo de embeddings perdió inteligencia cuando el RAG empieza a devolver cero resultados o documentos irrelevantes. En realidad, el índice vectorial casi siempre está bien: lo que falló fue la tubería *antes* del ranking. El usuario escribe como humano en un chat ('¿por qué no pasó mi tarjeta?'), mientras tus docs hablan de 'fallos de autorización 3DS'. Y el bug más traicionero de producción ocurre cuando filtras por cliente o fecha *después* de pedir el Top-K global: si los 5 vecinos más cercanos globales pertenecen a otro año u otro tenant, tu filtro post-ranking vacía la lista y devuelve cero resultados aunque el índice esté lleno de respuestas válidas."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Semántica vs. Léxica, Rewriting y Pre-Filtering

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    U["Query Cruda Usuario: '¿me cobran doble si reintento?'"] --> RW["1. Query Rewriter (ps_075): desambigua + alinea al vocabulario del corpus"]
    M["Filtro Metadatos: tenant='acme' AND year>=2024"] --> PF["2. Pre-Filter (ps_076): reduce espacio candidato ANTES del scoring"]
    RW -->|"Query reescrita"| RK["3. Scorer Semántico / Léxico (ps_072)"]
    PF -->|"Subconjunto válido"| RK
    RK --> OUT["Top-K Completo y Seguro (k elementos si existen)"]
```

### Analogía Clave y Arquitectura de 3 Piezas
- **Aduana + Traductor + Archivo etiquetado:**
  1. **Semántica vs. Léxica (`ps_072`):** La búsqueda **léxica** exige coincidencia exacta de tokens (invencible para códigos `ERR_504`, SKUs o siglas); la búsqueda **semántica** proyecta significado en el espacio vectorial (invencible para sinónimos y paráfrasis como *"se cayó el cobro"* $\leftrightarrow$ *"timeout en pasarela de pagos"*). En producción necesitas saber cuándo domina cada señal.
  2. **Query Rewriting (`ps_075`):** Antes de buscar, un módulo ligero reescribe la pregunta cruda separando **jerga coloquial / pronombres del historial** del **vocabulario canónico del dominio** (p. ej. expandir `"eso que pasó ayer con mi factura"` $\rightarrow$ `"error de facturación emisión comprobante CFDI"`), manteniendo la intención intacta sin inventar hechos.
  3. **Pre-Filtering vs. Post-Filtering (`ps_076`):** Filtrar metadatos (`tenant_id`, `status="published"`, `year >= 2024`) **antes** del ranking garantiza que el selector Top-K explore el universo autorizado completo hasta llenar los $k$ cupos (y además impide fugas entre *tenants*!).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza del Bug Fatal de Post-Filtering y Debate con Sofía

### Visual Comparativo en Pizarra
```text
Índice (6 docs), queremos k = 2 con filtro obligatorio:  category == "billing"

Scores de similitud coseno contra la query reescrita:
  d1 (category="auth")    : 0.95
  d2 (category="auth")    : 0.91
  d3 (category="network") : 0.87
  d4 (category="billing") : 0.74
  d5 (category="billing") : 0.68
  d6 (category="billing") : 0.40

❌ Ruta Post-Filtering (k=2):
   Paso 1: Top-2 global          ──► [d1 (0.95), d2 (0.91)]
   Paso 2: Aplicar filtro        ──► d1 es "auth" (fuera), d2 es "auth" (fuera)
   Resultado devuelto            ──► []  💥 ¡0 resultados cuando había 3 docs válidos!

✅ Ruta Pre-Filtering (k=2):
   Paso 1: Filtrar category=="billing" ──► [d4, d5, d6]
   Paso 2: Rankear y tomar Top-2       ──► [d4 (0.74), d5 (0.68)] ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si `post-filtering` con `k=2` puede devolver vacío, ¿por qué no simplemente pido `Top-20` en el índice vectorial y luego filtro? ¡Y en Query Rewriting, por qué no meto 15 sinónimos por palabra para subir el Recall?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué "pedir `Top-20` y post-filtrar" sigue rompiéndose (y es inseguro):** Si un filtro es muy selectivo (ej. `tenant_id == "startup_pequena"` que representa el `0.5%` del índice), es estadísticamente normal que **ninguno** de los `Top-20` o `Top-100` globales pertenezca a ese cliente, devolviendo igual `[]` o `< k` resultados (*starvation*). Peor aún: con índices aproximados (HNSW), post-filtrar desperdicia cómputo en vecinos de otros tenants y exige **sobre-muestrear dinámicamente** o usar filtros integrados/pre-filtrado por máscara para garantizar cobertura y aislamiento multi-tenant.
  2. **Por qué la sobre-expansión en Query Rewriting daña la precisión (*query drift*):** Agregar 15 sinónimos genéricos diluye el vector o dispara falsos positivos léxicos. Un buen rewriter resuelve correferencias (`"él"`, `"eso"`), normaliza siglas/jerga al glosario del corpus y preserva términos exactos (códigos, versiones, nombres propios) sin mutarlos.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Post-filtering con filtro altamente selectivo** | Corpus de 1,000 docs; solo `2` tienen `tenant == "t99"`, con similitud `0.52`, y pides `k=2` | **Pre-filtrar antes del ranking** devuelve exactamente esos `2` documentos (`len == 2`), nunca `[]` ni `< k` por culpa de vecinos globales de otros tenants. |
| **2. Query Rewriter mutando entidades literales o códigos** | Query: `"Error HTTP_429 en SDK v2.4 al refrescar token"` | El rewriter puede añadir contexto (`"rate limit throttling"`), pero **jamás debe borrar ni parafrasear** `"HTTP_429"` o `"v2.4"`, o romperá el match léxico exacto. |
| **3. Filtros vacíos, múltiples condiciones o 0 coincidencias reales** | `filters = {}` (sin filtro) o `filters = {"year": 2030}` (ningún doc cumple) | `filters = {}` debe devolver el ranking sobre todo el corpus; si ningún documento cumple el pre-filtro, devolver `[]` limpio sin lanzar `ValueError` ni ignorar el filtro como fallback inseguro. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes 5 chunks con metadatos y similitud ya calculada frente a la query reescrita `"política de reembolsos 3DS"`, y solicitas **`k = 2`** con filtro **`region == "EU"`**:
- `c1`: `region="US"`, `score=0.96`
- `c2`: `region="US"`, `score=0.92`
- `c3`: `region="LATAM"`, `score=0.89`
- `c4`: `region="EU"`, `score=0.78`
- `c5`: `region="EU"`, `score=0.71`

¿Qué devuelve un pipeline correcto con **Pre-Filtering** frente a un bug de **Post-Filtering**?

- **A)** Pre-Filtering devuelve `[c4, c5]`; Post-Filtering sobre `Top-2` global devuelve `[]`
- **B)** Pre-Filtering devuelve `[c1, c2]` ignorando `region` porque tienen mayor score que `0.80`
- **C)** Post-Filtering devuelve `[c4, c5]` automáticamente aunque corte primero en `Top-2`
- **D)** Si no hay documentos con `region == "EU"`, Pre-Filtering debe ignorar el filtro y devolver `[c1, c2]`

*(Respuesta correcta: **A**. ¡Nunca hagas fallback silencioso quitando filtros de seguridad o tenant! Abre ahora `week_04_advanced_retrieval/ps_072_semantic_vs_lexical_search/starter.py`, `ps_075_rewrite_query_before_search/starter.py` y `ps_076_metadata_pre_filtering/starter.py` en Antigravity o VS Code).*
