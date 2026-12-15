# Cápsula OpenMAIC (20 min): Interacción Tardía (ColBERT MaxSim): Puntuando Token por Token

- **Curso:** CS-480 · **Semana 4 (`week_04_advanced_retrieval`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Entre el Bi-Encoder (rápido pero ciego al detalle por comprimir un documento entero en 1 vector) y el Cross-Encoder (preciso pero lento porque no precomputa documentos), **ColBERT (Late Interaction)** precomputa matrices de embeddings por token `(L_d, d)` y puntúa cada consulta `(L_q, d)` mediante el operador **`MaxSim`** ($\sum_i \max_j \cos(q_i, d_j)$), preservando coincidencias finas a cambio de mayor memoria en disco/RAM.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_04_advanced_retrieval/ps_122_colbert_late_interaction/starter.py` y `mp03_part2_reranking_benchmark/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo local (chunks de 1 sola frase monotemática):
  1 vector [CLS]/mean-pool por doc  ──► Captura el único tema del párrafo ✅

En producción (docs largos multi-tema, parámetros exactos, SLA ajustado):
  Documento largo (250 tokens): habla de Auth, Billing, Retries, Cache y una nota
  crítica: "El flag `--strict-idempotency` evita doble cobro en webhooks."

  1) Bi-Encoder (1 vector promedio):
     Promedia 250 tokens de 5 temas ──► 💥 La señal de `--strict-idempotency` se diluye!
  2) Cross-Encoder sobre 1,000 docs:
     Recalcula Transformer completo   ──► 💥 Demasiado lento sin GPU masiva!
  3) ColBERT Late Interaction (`ps_122`):
     Cada token del doc conserva su propio vector offline -> `MaxSim` rescata el match exacto! ✅
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar el **Triángulo de Compromiso de Retrieval**:
  - Vértice 1: **Bi-Encoder** (`1 vector/doc`, ultra rápido, baja resolución fina).
  - Vértice 2: **Cross-Encoder** (`0 vectores offline`, máxima precisión, `O(K)` pesado).
  - Vértice 3: **ColBERT Late Interaction** (`L_d vectores/doc` offline, interacción `MaxSim` liviana en producto punto, alta precisión + costo controlado de memoria).

### Guion de Voz (Profesor IA)
> "Cuando un documento técnico tiene 300 palabras cubriendo cuatro temas distintos, colapsarlo en un único vector `[CLS]` o `mean_pool` es como licuar una ensalada: pierdes cada ingrediente por separado. Si el usuario pregunta por un parámetro específico o una cláusula escondida en el tercer párrafo, el promedio global lo aplasta. Por otro lado, el Cross-Encoder resuelve ese problema pero exige correr todo el Transformer por cada par en tiempo real. ColBERT inventó un punto intermedio brillante llamado *Late Interaction*: guarda un embedding por cada token del documento offline, y pospone el encuentro con la consulta hasta una operación matricial rapidísima llamada `MaxSim`."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Matrices por Token y el Operador `MaxSim`

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    Q["Query (L_q tokens)"] --> EQ["Encoder Query -> Matriz Q (L_q, d) L2-norm"]
    D["Doc Precomputado Offline"] --> ED["Matriz D (L_d, d) L2-norm"]
    EQ --> SIM["Producto Matricial S = Q @ D^T  -> shape (L_q, L_d)"]
    ED --> SIM
    SIM --> MAX["max sobre eje j (mejor token del doc para cada token i de query)"]
    MAX --> SUM["sum sobre eje i (1..L_q) -> Score ColBERT MaxSim"]
    SUM --> BENCH["Benchmark MP3 Parte 2: Recall@k + MRR + Latencia"]
```

### Analogía Clave y Ecuación Exacta
- **Lista de compras buscando cada ingrediente en el pasillo exacto:**
  1. **Representación desacoplada (`ps_122`):** La consulta produce $L_q$ vectores unitarios $\{q_1, \dots, q_{L_q}\} \in \mathbb{R}^{L_q \times d}$; cada documento ya tiene precomputados offline sus $L_d$ vectores unitarios $\{d_1, \dots, d_{L_d}\} \in \mathbb{R}^{L_d \times d}$.
  2. **Operador `MaxSim` (Asimétrico):** Para **cada token de la query $q_i$**, buscamos su máxima similitud coseno contra cualquier token del documento $d_j$, y **sumamos sobre todos los tokens de la query**:
     $$\text{Score}_{\text{ColBERT}}(Q, D) = \sum_{i=1}^{L_q} \max_{j=1}^{L_d} \cos(q_i, d_j) = \sum_{i=1}^{L_q} \max_{j=1}^{L_d} \left( q_i \cdot d_j \right)$$
  3. **Puente directo a `mp03_part2_reranking_benchmark`:** En el cierre del Proyecto 3 compararás sobre el catálogo real la tubería base (BM25 / Denso / RRF de Parte 1) frente a tus rerankers de Semana 4 (Cross-Encoder + ColBERT `MaxSim`), midiendo `Recall@k`, `MRR` y latencia bajo presupuesto.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza de `Q @ D^T`, Trade-off de Memoria y Debate con Mateo

### Visual Comparativo en Pizarra
```text
1) Traza Matricial MaxSim (Query: 2 tokens ["rotar", "token"] | Doc: 3 tokens ["guía", "renovar", "jwt"]):
   Matriz de similitud coseno S = Q @ D^T  (shape 2 x 3):
                 doc_0("guía")  doc_1("renovar")  doc_2("jwt")
   q_0("rotar"): [    0.15,         0.88,            0.30    ]  ──► max_j = 0.88
   q_1("token"): [    0.10,         0.25,            0.92    ]  ──► max_j = 0.92
   ────────────────────────────────────────────────────────────────────────────
   Score MaxSim = 0.88 + 0.92 = 1.80  (ignora "guía" sin diluir el score!)

2) Costo de Memoria / Almacenamiento (1,000,000 docs, L_d = 128 tokens promedio):
   Bi-Encoder (1 x d=768, FP32)         :  ~3.0 GB RAM ✅ Compacto
   ColBERT ingenuo (128 x d=768, FP32)  : ~384 GB RAM 💥 ¡128x más grande!
   ColBERT práctico (proy d=128 + 2-bit):  ~4.0 GB RAM ✅ (proyección + cuantización / Etapa 2!)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿en serio vale la pena guardar 128 vectores por documento si eso multiplica la memoria por `128x`? ¡Y además, en `MaxSim`, por qué usan `max_j` en lugar de `mean_j` sobre los tokens del documento para ser más justos con todo el párrafo?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `max_j` (y nunca `mean_j`) y suma sobre `i` (y nunca sobre `j`):** Si cambias `max_j` por `mean_j`, regresas al promedio que diluye `"jwt"` entre otros `200` tokens no relacionados del documento! Y si sumaras sobre `j` (tokens del documento) en lugar de `i` (tokens de la query), un documento de `1,000` tokens tendría un score `10x` mayor que una respuesta concisa de `100` tokens solo por longitud.
  2. **Cómo se doma el trade-off de memoria en producción:** Nunca despliegas ColBERT en FP32 crudo de `d=768`. Primero proyectas cada token a baja dimensión (`d=128` o `64`, reduciendo `6x–12x`) y cuantizas en `int8` o `2 bits` (ColBERTv2). Alternativamente, usas ColBERT `MaxSim` como **reranker de Etapa 2** sobre los `Top-100` candidatos en memoria o disco rápido.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Sumar sobre eje equivocado o usar `mean_j`** | `S.max(axis=0).sum()` (suma sobre tokens del doc `j`) o `S.mean(axis=1).sum()` | Usar estrictamente `S.max(axis=1).sum()`: máximo a lo largo de los tokens del documento (`axis=1`) para cada token de la query, y suma sobre los tokens de la query (`axis=0`). |
| **2. Tokens `<pad>` o embeddings de token sin normalizar L2** | Matriz `D` incluye 40 filas `<pad>` no enmascaradas o vectores con norma `8.0` | Normalizar L2 **cada vector de token por separado** (con protección ante norma cero) y filtrar/enmascarar posiciones `<pad>` antes de calcular `max_j`, o un padding contaminado secuestrará el máximo. |
| **3. Query o documento vacío (`L_q == 0` o `L_d == 0`)** | `q_tokens = []` o `d_tokens = np.empty((0, d))` | `np.max` sobre un eje de longitud `0` lanza `ValueError: zero-size array`: validar dimensiones vacías al inicio y devolver `0.0` de forma determinista. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Calcula el score **ColBERT `MaxSim`** (`ps_122`) para la matriz de similitud coseno `S = Q @ D^T` (tokens ya normalizados L2) de una query de **2 tokens** frente a dos documentos de **3 tokens**:

```text
Doc A:                  Doc B:
q0: [0.20, 0.90, 0.10]  q0: [0.60, 0.55, 0.50]
q1: [0.85, 0.15, 0.20]  q1: [0.60, 0.55, 0.50]
```

¿Cuál es el score exacto de `Doc A` y `Doc B`, y cuál gana?

- **A)** `Doc A = (0.2+0.9+0.1)/3 + (0.85+0.15+0.2)/3 = 0.80`; `Doc B = 1.10` -> gana `Doc B`
- **B)** `Doc A = 0.90 + 0.85 = 1.75`; `Doc B = 0.60 + 0.60 = 1.20` -> **gana `Doc A`** porque ambos tokens de la query encuentran picos exactos en tokens distintos del documento
- **C)** `Doc A = 0.90 + 0.90 = 1.80` tomando el máximo global por columna del documento
- **D)** `Doc A = 0.90 * 0.85 = 0.765` porque `MaxSim` multiplica los máximos

*(Respuesta correcta: **B**. Observa cómo un promedio (`mean_j`) habría coronado a `Doc B` por palabras medianamente parecidas, mientras `MaxSim` premia a `Doc A` por cubrir con alta precisión ambos conceptos de la query! Abre ahora `week_04_advanced_retrieval/ps_122_colbert_late_interaction/starter.py` y luego integra el benchmark completo en `week_04_advanced_retrieval/mp03_part2_reranking_benchmark/starter.py`).*
