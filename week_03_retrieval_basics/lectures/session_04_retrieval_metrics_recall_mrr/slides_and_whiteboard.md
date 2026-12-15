# Cápsula OpenMAIC (20 min): Evaluación Científica de Recuperación: Recall@k y MRR

- **Curso:** CS-480 · **Semana 3 (`week_03_retrieval_basics`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *No puedes optimizar un retriever por "intuición" (*vibe check*): necesitas medir `Recall@k` (cobertura de evidencia) y `MRR` (qué tan arriba aparece el primer acierto) juntos para detectar cuando uno engaña sin el otro y demostrar en `mp03_part1` que RRF híbrido vence a BM25 y Denso por separado.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_03_retrieval_basics/ps_024_measure_recall_and_mrr/starter.py` y `mp03_part1_hybrid_catalog_search/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En un equipo sin evaluación científica ("Probé 3 preguntas y se ve bien"):
  "Cambiamos chunk_size de 400 a 1200 y subimos de v1 a v2!"  ──► Desplegado por vibes 🚀

En producción sobre 500 consultas reales:
  1) Solo mides Recall@10 = 1.00   ──► 💥 El doc correcto siempre llega en el puesto #9 o #10!
                                          (En top-3 o por Lost in the Middle, el LLM falla igual)
  2) Solo mides MRR = 1.00         ──► 💥 Acierta 1 doc en #1, pero olvida los otros 3 docs clave!
  3) Duplicados en retrieved[:k]   ──► 💥 3 chunks del mismo doc inflan Recall@5 a 1.5 (> 1.0)!
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un tablero con **dos agujas de vuelo obligatorias**: `Recall@k (¿Llegó toda la evidencia?)` y `MRR (¿Qué tan arriba aterrizó el primer acierto?)`.
- Tachar `"Probamos 3 queries a mano"` y escribir: **"Dataset Gold (Qrels) -> BM25 vs. Denso vs. RRF -> Recall@k + MRR"**.

### Guion de Voz (Profesor IA)
> "Todo cambio en chunking, modelo de embeddings o parámetros de BM25 sin métricas reproducibles es adivinar a ciegas. Pero elegir una sola métrica también engaña: un retriever puede tener `Recall@10 = 1.0` enterrando la respuesta en la posición 10, donde el contexto reducido o el efecto *Lost in the Middle* (Paper 01) destruyen al generador; o tener `MRR = 1.0` trayendo solo 1 de 4 documentos necesarios. Hoy construimos el evaluador científico de `ps_024` para validar todo tu motor híbrido en `mp03_part1`."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Las Dos Lentes y el Puente a MP3 Parte 1

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    CAT["Catálogo CS-480 (MP3 Parte 1)"] --> CHK["Chunker + Provenance (doc_id)"]
    CHK --> BM["Índice BM25 (ps_040)"]
    CHK --> DN["Índice Denso (ps_004/005/006)"]
    BM --> RRF["Fusión Híbrida RRF (ps_047)"]
    DN --> RRF
    RRF -->|"Top-K doc_ids"| EVAL["Evaluador ps_024 vs. Gold Qrels"]
    EVAL --> M1["Recall@k: Cobertura"]
    EVAL --> M2["MRR: Ranking del 1.er acierto"]
```

### Analogía Clave y Definiciones Exactas
- **Camión de rescate vs. Sala de triaje de emergencias:**
  1. **`Recall@k` (Cobertura del camión):** Para una consulta $q$ con conjunto relevante $R_q \neq \emptyset$:
     $$\text{Recall@}k(q) = \frac{|\text{TopK\_Único}(q) \cap R_q|}{|R_q|}$$
     Responde: *¿qué fracción de todos los documentos relevantes logramos meter dentro de los primeros $k$ resultados?*
  2. **`MRR` — Mean Reciprocal Rank (Urgencia en triaje):** Sea $\text{rank}_1(q) \in \{1, \dots, k\}$ la posición 1-based del **primer** documento relevante en $\text{TopK}(q)$:
     $$\text{RR}(q) = \begin{cases} \frac{1}{\text{rank}_1(q)} & \text{si hay al menos 1 acierto en } \text{TopK} \\ 0 & \text{si no hay acierto} \end{cases}, \qquad \text{MRR} = \frac{1}{|Q|} \sum_{q \in Q} \text{RR}(q)$$
  3. **Puente directo a `mp03_part1_hybrid_catalog_search` (22 pasos):** Integrarás chunking, provenance, BM25, embeddings densos y fusión RRF sobre el catálogo real de problemas, usando `Recall@k` y `MRR` para demostrar empíricamente qué retriever gana.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Cuando Una Métrica Engaña sin la Otra (Traza + Debate)

### Visual Comparativo en Pizarra
```text
Evalúas dos retrievers en k = 5 sobre Q1 (relevantes = {A, B, C, D}) y Q2 (relevantes = {X}):

  Retriever Alfa ("Todo al fondo"):
    Q1: [n1, A, B, C, D]   ──► Recall@5 = 4/4 = 1.00 | RR = 1/2 = 0.50
    Q2: [n1, n2, n3, n4, X]──► Recall@5 = 1/1 = 1.00 | RR = 1/5 = 0.20
    Promedio Alfa: Recall@5 = 1.00 ✅  pero  MRR@5 = 0.35 ⚠️ (¡el LLM solo lee top-2 o sufre en el medio!)

  Retriever Beta ("Solo el primero"):
    Q1: [A, n1, n2, n3, n4]──► Recall@5 = 1/4 = 0.25 | RR = 1/1 = 1.00
    Q2: [X, n1, n2, n3, n4]──► Recall@5 = 1/1 = 1.00 | RR = 1/1 = 1.00
    Promedio Beta: MRR@5 = 1.00 ✅     pero  Recall@5 = 0.625 ⚠️ (¡en Q1 faltó 75% de la evidencia!)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si Alfa tiene `Recall@5 = 1.00` y de todas formas le paso los 5 chunks al LLM en el prompt, ¿por qué me importa que `MRR` sea `0.35`? ¡Y si una query de evaluación viene con `relevant = set()`, pongo `Recall = 1.0` porque no falló nada!"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `MRR` bajo destruye un sistema RAG aunque `Recall@k = 1.0`:** Primero, en **Paper 01 (*Lost in the Middle*)** viste que el LLM ignora información enterrada en posiciones intermedias o tapada por 4 distractores arriba. Segundo, en **Paper 02 (*RAG*)** el retriever trunca a `top-k` pequeño y pondera por $p_\eta(z \mid x)$: poner ruido en los puestos `#1–#4` degrada tanto el contexto como la probabilidad marginal. Tercero, si mañana recortas el presupuesto de tokens de `k=5` a `k=3`, Alfa pierde `Q2` por completo.
  2. **Por qué `relevant == set()` nunca debe producir `1.0` ni `NaN`:** `0 / 0` es indeterminado. Una consulta sin documentos relevantes etiquetados no permite medir *recall* (debe excluirse del promedio o validarse explícitamente según el contrato), jamás contaminar el promedio con `NaN` o `1.0` artificial.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Duplicados en `retrieved` inflando `Recall@k` > 1.0** | `retrieved = ["d1", "d1", "d1", "d2"]`, `relevant = {"d1", "d2"}`, `k = 3` | Deduplicar `retrieved` preservando el orden antes de evaluar o usar `set(top_k) & relevant`: si cuentas `"d1"` 3 veces obtendrías `3/2 = 1.5` en `Recall@3`. |
| **2. Contar todos los aciertos en `RR` o dividir por `len(relevant) == 0`** | `retrieved = ["d1", "d2"]`, ambos en `relevant`; o query con `relevant = set()` | `Reciprocal Rank` solo usa el **primer** relevante (`break` -> `1/1 = 1.0`, jamás `1/1 + 1/2 = 1.5`). Si `relevant` está vacío o `k <= 0`, manejar sin `ZeroDivisionError` ni `NaN`. |
| **3. Desajuste chunk vs. documento en `mp03_part1`** | El índice recupera `["doc1#c0", "doc1#c2", "doc2#c0"]`, pero los *qrels* evalúan `{"doc1", "doc2"}` | Mapear cada chunk recuperado a su `doc_id` vía `Provenance` y **colapsar chunks repetidos del mismo documento** antes de cortar `[:k]`, o perderás el puesto `#2` por contar dos veces `"doc1"`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Evalúas `k = 3` en `ps_024` sobre dos consultas:
- **Q1:** `retrieved = ["d1", "d1", "d2", "d3"]`, `relevant = {"d1", "d3"}`
- **Q2:** `retrieved = ["d9", "d4", "d5", "d6"]`, `relevant = {"d4", "d5"}`

Si deduplicas `retrieved` preservando orden **antes** de tomar los primeros `k = 3` documentos distintos (como harás en `mp03_part1` al agrupar chunks por `doc_id`):

- **A)** `Recall@3` promedio = `0.75` (`Q1` pierde `"d3"` por el duplicado) y `MRR@3 = 1.00`
- **B)** En `Q1` los primeros 3 distintos son `["d1", "d2", "d3"]` (`Recall=1.0, RR=1.0`), en `Q2` son `["d9", "d4", "d5"]` (`Recall=1.0, RR=0.5`); promedio **`Recall@3 = 1.00`, `MRR@3 = 0.75`**
- **C)** En `Q1` `RR = 1/1 + 1/3 = 1.333` porque hay dos relevantes dentro del Top-3
- **D)** `Q1` obtiene `Recall@3 = 1.50` porque `"d1"` aparece dos veces y `"d3"` una vez

*(Respuesta correcta: **B**. Nota cómo si cortas `[:3]` **sin deduplicar chunks por `doc_id` antes**, `"d3"` habría quedado fuera en `Q1` y `Recall@3` caería a `0.50`! Abre ahora `week_03_retrieval_basics/ps_024_measure_recall_and_mrr/starter.py` y luego integra toda la semana en `week_03_retrieval_basics/mp03_part1_hybrid_catalog_search/starter.py`).*
