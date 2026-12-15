# Cápsula OpenMAIC (20 min): BM25 desde Cero y Fusión Híbrida con Reciprocal Rank Fusion (RRF)

- **Curso:** CS-480 · **Semana 3 (`week_03_retrieval_basics`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Los embeddings densos fallan en códigos exactos y entidades literales (como vio Paper 02 RAG en FEVER); BM25 domina la búsqueda léxica mediante saturación TF, normalización por longitud e IDF estable, y Reciprocal Rank Fusion (`1 / (k + rank)`) combina BM25 + Denso sin calibrar escalas incompatibles.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_03_retrieval_basics/ps_040_build_bm25_from_scratch/starter.py` y `ps_047_fuse_bm25_dense_rrf/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo con frases genéricas:
  Búsqueda solo densa ("¿Cómo reinicio?")  ──► Coseno 0.86 ✅
  Suma ingenua: score = bm25 + cosine     ──► A veces acierta ✅

En producción (SKUs, errores HTTP, logs largos, corpus heterogéneos):
  1) Query "Error ERR_AUTH_409 en pod v2"  ──► 💥 Denso devuelve "ERR_AUTH_401" (vecino cercano, ID erróneo!)
  2) Contar TF lineal (sin saturación)    ──► 💥 Un log gigante que repite "timeout" 80 veces gana el Top-1
  3) Sumar bm25_score + cosine_score      ──► 💥 BM25 (18.4) aplasta al coseno (0.91): ¡la rama densa muere!
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un termómetro roto donde **BM25 marca `[0 .. 35+]`** y **Coseno marca `[-1 .. 1]`**: tachar `bm25 + cosine` con una `X` roja.
- Recordar el hallazgo del **Paper 02 (RAG)**: en claims centrados en entidades (*FEVER*), **RAG-BM25 supera a RAG denso** (`75.1%` vs `74.5%` en FVR-3).

### Guion de Voz (Profesor IA)
> "La búsqueda vectorial es brillante para sinónimos como 'auto' y 'coche', pero ciega ante códigos exactos como `SKU-9042B` o `HTTP 504`. Por eso en el Paper 02 de RAG, cuando las consultas dependen de entidades exactas como en FEVER, BM25 vence al retriever denso. Hoy implementamos BM25 desde cero evitando el spam de palabras con saturación TF, y luego fusionamos BM25 y búsqueda densa con RRF para capturar lo mejor de ambos mundos sin calibrar scores incompatibles."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Anatomía de BM25 y Fusión RRF

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    Q["Query del Usuario"] --> B["Rama Léxica: BM25 (TF saturada + IDF estable + norm dl/avgdl)"]
    Q --> D["Rama Densa: Embeddings L2 + Similitud Coseno"]
    B -->|"Ranking por posiciones (1, 2, 3...)"| RRF["Fusión RRF: sum 1 / (k + rank)"]
    D -->|"Ranking por posiciones (1, 2, 3...)"| RRF
    RRF --> OUT["Top-K Híbrido Robusto"]
```

### Analogía Clave y Ecuaciones Exactas
- **Dos jueces con escalas incompatibles decidiendo por medallas de posición:**
  1. **Fórmula exacta de BM25 (`ps_040`):** Para cada término $t \in Q$ en el documento $D$ de longitud $dl$:
     $$\text{score}(D, Q) = \sum_{t \in Q} \text{IDF}(t) \cdot \frac{tf \cdot (k_1 + 1)}{tf + k_1 \cdot \left(1 - b + b \cdot \frac{dl}{\text{avgdl}}\right)}$$
     - **Saturación TF (`k1`, típico `1.2`–`1.5`):** Cada repetición extra aporta rendimientos decrecientes hasta un techo asintótico de `(k1 + 1)`.
     - **Normalización de longitud (`b`, típico `0.75`):** Un doc largo (`dl > avgdl`) necesita más repeticiones para obtener el mismo crédito que un párrafo conciso.
     - **IDF estable (suavizado `+1`):** $\text{IDF}(t) = \ln\!\left(1 + \frac{N - df(t) + 0.5}{df(t) + 0.5}\right)$ garantiza $\text{IDF}(t) > 0$ incluso si la palabra aparece en más del 50% de documentos.
  2. **Reciprocal Rank Fusion (`ps_047`):** $\text{RRF}(d) = \sum_{r} \frac{1}{k + \text{rank}_r(d)}$ (con $k = 60$ y `rank` 1-based). Ignora los valores crudos de cada motor y premia a los documentos consistentes arriba en **ambos** rankings.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza Numérica y Debate con Sofía

### Visual Comparativo en Pizarra
```text
1) Saturación TF en BM25 (k1 = 1.5, b = 0.75, dl = avgdl -> factor = 1.0):
   tf = 1   ──► (1 * 2.5) / (1 + 1.5)     = 1.00
   tf = 5   ──► (5 * 2.5) / (5 + 1.5)     = 1.92
   tf = 100 ──► (100 * 2.5) / (100 + 1.5) = 2.46  (¡techo k1 + 1 = 2.50, imposible spammear!)

2) Suma Cruda vs. RRF (k = 60):
   Doc A (exacto + semántico): BM25=12.0 (#2), Coseno=0.88 (#1)
   Doc B (spam de palabra)   : BM25=18.5 (#1), Coseno=0.20 (#50)
   ❌ Suma cruda (bm25 + cos): Doc B = 18.70 > Doc A = 12.88   💥 Gana el spam!
   ✅ RRF (1 / (60 + rank))  : Doc A = 1/62 + 1/61 = 0.03252
                               Doc B = 1/61 + 1/110 = 0.02548  ✅ Gana Doc A por consenso!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué toda esa fracción de `k1` y `b` en BM25? Si un documento dice `kubernetes` 50 veces, ¿no es más relevante que uno que lo dice 3 veces? Y en fusión híbrida, ¿por qué no hacer min-max `[0, 1]` sobre los scores de BM25 y coseno en lugar de tirar la magnitud usando RRF?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué la saturación TF y `b` son vitales:** Si un manual de 40 páginas menciona `kubernetes` 50 veces en el pie de página o en ejemplos tangenciales, bajo TF crudo aplasta a un runbook de 12 líneas enfocado exactamente en `kubernetes`. La saturación (`tf/(tf + k1...)`) frena el spam pasado `3–5` ocurrencias, y `b` ajusta por el tamaño del documento (`dl / avgdl`).
  2. **Por qué Min-Max falla frente a RRF en producción:** Primero, si una consulta devuelve todos los scores iguales (`max == min`), Min-Max divide por `0`. Segundo, si un único documento tiene un BM25 extremo (`45.0`) y los demás están entre `2.0` y `6.0`, Min-Max comprime todo el pelotón relevante entre `0.04` y `0.13` perdiendo contraste. RRF depende **solo del rango ordinal**, no necesita calibración ni hiperparámetros por dominio, y recompensa el acuerdo entre motores.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. IDF negativo o `ZeroDivisionError` en `avgdl == 0` / `dl == 0`** | Corpus vacío, todos los docs vacíos (`dl = 0`), o término presente en `8` de `10` docs (`df > N/2`) | Usar siempre IDF suavizado `ln(1 + (N - df + 0.5) / (df + 0.5))` para que jamás sea `< 0`; si el corpus o `avgdl == 0` o doc vacío (`dl == 0`), devolver score `0.0` seguro sin dividir entre cero. |
| **2. Documento presente en una sola lista o rango 0-based en RRF** | `bm25_ranks = ["d1", "d2"]`, `dense_ranks = ["d2", "d3"]` (`d1` falta en Denso, `d3` falta en BM25) | Usar rango **1-based** (`1, 2, ...`) en `1 / (k + rank)` y acumular contribuciones solo de las listas donde el documento **sí apareció** (jamás descartar `d1` ni inventar rango `0`). |
| **3. Empates de score RRF y duplicados dentro de un mismo ranking** | `d1` en `(rank 1, rank 3)` y `d2` en `(rank 3, rank 1)`, o `d1` repetido dos veces en la misma lista | Deduplicar cada lista de entrada conservando solo la mejor posición (menor rango) de cada `doc_id` para evitar auto-inflación, y ordenar con desempate determinista `(-score, doc_id)`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Fusionas dos rankings con **RRF (`k = 60`, rango 1-based)**:
- **BM25 Top-3:** `["doc_X", "doc_Y", "doc_Z"]`
- **Denso Top-3:** `["doc_W", "doc_X", "doc_Y"]`

Y en tu índice BM25 tienes un término común `"api"` que aparece en **8 de 10** documentos (`N=10, df=8`). ¿Qué ocurre?

- **A)** `doc_W` gana el Top-1 RRF (`1/61 ≈ 0.01639`); con `ln((N - df + 0.5)/(df + 0.5))` sin `+1`, `"api"` ayuda sumando puntos positivos
- **B)** `doc_X` gana el Top-1 RRF (`1/61 + 1/62 ≈ 0.03252 > doc_Y: 1/62 + 1/63 ≈ 0.03200 > doc_W: 1/61 ≈ 0.01639`); y el IDF estable con `ln(1 + ...)` evita que `"api"` tenga peso negativo
- **C)** `doc_W` se descarta de la fusión porque no apareció en el ranking de BM25
- **D)** BM25 escala linealmente sin límite con `tf`, por lo que `tf=100` vale exactamente `100` veces más que `tf=1`

*(Respuesta correcta: **B**. Abre ahora `week_03_retrieval_basics/ps_040_build_bm25_from_scratch/starter.py` y `week_03_retrieval_basics/ps_047_fuse_bm25_dense_rrf/starter.py` en Antigravity o VS Code).*
