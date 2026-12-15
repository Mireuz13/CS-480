# Cápsula OpenMAIC (20 min): Bi-Encoders vs. Cross-Encoders: Reranking de Alta Precisión

- **Curso:** CS-480 · **Semana 4 (`week_04_advanced_retrieval`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un Bi-Encoder comprime toda la información en vectores independientes para recuperar candidatos en `O(1)` respecto al corpus, pero pierde interacciones finas y negaciones; un Cross-Encoder ejecuta atención cruzada conjunta `query <-> doc` en `O(K)` por consulta, haciendo viable la máxima precisión dentro de un presupuesto de latencia mediante el embudo de 2 etapas `Retrieve Top-100 -> Rerank Top-5`.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_04_advanced_retrieval/ps_037_rerank_retrieved_chunks/starter.py` y `ps_073_cross_encoder_reranking/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo local (Bi-Encoder solo sobre 50 docs):
  "política de envíos internacionales" ──► Coseno 0.84 ✅

En producción (1,000,000 chunks, negaciones, SLA < 200 ms):
  1) Solo Bi-Encoder (1 vector por texto):
     Query: "planes que NO cobran comisión por retiro"
     Doc A: "Planes con comisión del 2% por retiro"       ──► Coseno 0.89 (#1) 💥 ¡Ignora el NO!
     Doc B: "Planes exentos de tarifa de extracción"     ──► Coseno 0.78 (#4)

  2) Solo Cross-Encoder sobre 1M docs:
     1,000,000 pares * 1.5 ms/par                        ──► 1,500 segundos (25 min por consulta!) 💥 Timeout!

  3) Embudo de 2 Etapas (Producción):
     Etapa 1 (Bi-Encoder/Híbrido): 1M -> Top-100 (~15 ms)
     Etapa 2 (Cross-Encoder):      100 -> Top-5  (~90 ms) ──► Total ~105 ms y Doc B sube al #1 ✅
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar el **Cuello de Botella de 1 Vector** (Bi-Encoder: dos islas separadas que solo se tocan al final con un producto punto) frente a un **Puente de Atención Completa** (Cross-Encoder: flechas cruzadas entre cada palabra de la query y cada palabra del chunk).
- Tachar `"Rerankear todo el corpus"` y escribir: **"Embudo 2 Etapas: Recall Barato (Top-100) -> Precisión Cara (Top-5)"**.

### Guion de Voz (Profesor IA)
> "Un Bi-Encoder es rapidísimo porque precalcula los vectores de tus documentos offline; cuando llega el usuario, solo codificas la pregunta una vez. Pero esa velocidad tiene un costo oculto: obligas a comprimir un párrafo entero de 300 palabras en un único vector sin que el documento haya visto jamás qué preguntó el usuario. Por eso el Bi-Encoder suele confundir 'sin comisión' con 'con comisión' o enterrar la respuesta exacta en el puesto #40. Por el otro extremo, correr un Cross-Encoder sobre un millón de chunks tardaría 25 minutos por pregunta. La arquitectura estándar de producción resuelve el dilema con un embudo de dos etapas calibrado por latencia."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Arquitectura `O(1)` vs `O(K)` y Embudo de 2 Etapas

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    Q["Query del Usuario"] --> E1["Etapa 1: Bi-Encoder / Híbrido ANN — O(1) online"]
    IDX["Índice Precomputado (1M docs offline)"] --> E1
    E1 -->|"Top-K=100 candidatos (~15 ms, alto Recall)"| E2["Etapa 2: Cross-Encoder [CLS] q [SEP] d [SEP] — O(K) en batch"]
    E2 -->|"Atención cruzada token ↔ token (~90 ms)"| TOP["Top-5 Final (alto MRR / Precisión)"]
    TOP --> LLM["Contexto LLM / Evaluador"]
```

### Analogía Clave y Complejidad Exacta
- **Catálogo rápido por etiquetas vs. Entrevista técnica cara a cara:**
  1. **Bi-Encoder (`O(1)` forward pass por query):** Codifica $q \mapsto \mathbf{u} \in \mathbb{R}^d$ y $d \mapsto \mathbf{v} \in \mathbb{R}^d$ **por separado**. Como $\mathbf{v}$ ya está guardado en FAISS/índice vectorial, la etapa de lectura neural no escala con el tamaño del corpus $N$. Su límite teórico es el *cuello de botella de información*: cero interacción entre tokens de $q$ y tokens de $d$ antes del producto punto.
  2. **Cross-Encoder (`O(K)` pares concatenados):** Empaqueta `[CLS] + tokens(query) + [SEP] + tokens(doc) + [SEP]` dentro de un **mismo Transformer**. En cada capa, los tokens de la pregunta atienden directamente a los tokens del documento (`query <-> doc`) y la cabeza sobre `[CLS]` emite un logit escalar de relevancia.
  3. **Presupuesto de Latencia (`SLA = 200 ms`):** No puedes indexar vectores de un Cross-Encoder porque cada par $(q, d)$ cambia la representación interna. Por eso **Etapa 1** recorta de $10^6 \to K=100$ en `~15 ms`, y **Etapa 2** procesa solo esos $K=100$ pares en un *batch* paralelo en `~90 ms` para entregar el **Top-5** al generador.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza de Latencia, Atención Cruzada y Debate con Mateo

### Visual Comparativo en Pizarra
```text
Presupuesto de Latencia en Producción (SLA objetivo <= 150 ms por búsqueda):
┌──────────────────────┬───────────────────────┬───────────────┬──────────────────────┐
│ Estrategia           │ Forward Passes / Q    │ Latencia      │ Veredicto            │
├──────────────────────┼───────────────────────┼───────────────┼──────────────────────┤
│ Bi-Encoder solo      │ 1 query (docs offline)│  ~15 ms       │ Rápido, MRR medio    │
│ Cross-Encoder 100%   │ 1,000,000 pares       │ ~25 minutos   │ 💥 Rompe SLA         │
│ Top-100 -> Rerank 5  │ 1 query + batch(100)  │ ~105 ms       │ ✅ Recall + Precisión │
│ Top-1000 -> Rerank 5 │ 1 query + batch(1000) │ ~950 ms       │ 💥 Excede SLA 6x     │
└──────────────────────┴───────────────────────┴───────────────┴──────────────────────┘

Atención cruzada en `[CLS] "sin tarifa oculta" [SEP] "cobra 5% adicional" [SEP]`:
  Bi-Encoder:   "tarifa" ↔ "cobra" se parecen mucho ──► score alto falso 💥
  Cross-Encoder: token "sin" atiende directo a "cobra 5%" ──► contradicción detectada -> score cae! ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si el Bi-Encoder falla por comprimir todo en 1 vector, ¿por qué no simplemente subo la dimensión del embedding de `384` a `4096` y me ahorro el Cross-Encoder? O al revés: si el Cross-Encoder es tan bueno, ¿por qué pasarle solo `Top-100` y no `Top-2000` para asegurar 100% de Recall?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué ampliar `dim=4096` en un Bi-Encoder no reemplaza al Cross-Encoder:** El problema no es solo capacidad numérica del vector, sino **aislamiento arquitectónico**: el encoder de documentos nunca sabe con qué fragmento de la pregunta va a competir (negaciones condicionales, comparaciones de fechas `"antes de 2023"` vs `"2024"`, o correferencias multi-término). Solo la atención cruzada conjunta `query <-> doc` computa esa comparación dinámica.
  2. **Por qué `K` es una perilla de Pareto entre Recall y Latencia:** Subir $K$ de `100` a `2000` multiplica por `20x` el costo del Transformer en Etapa 2 (pasando de `~90 ms` a `~1.8 s`), violando el presupuesto de latencia del agente. La regla de ingeniería es medir `Recall@K` de Etapa 1: si tu retriever híbrido ya mete la evidencia en el **Top-50 o Top-100** en el 96% de los casos, rerankear más allá de `K=100` quema cómputo para ganar casi nada.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Techo duro de Recall en Etapa 1 (`K` muy chico o muy grande)** | El chunk correcto quedó en el puesto `#120` de Etapa 1 y pasas `K=20` al reranker; o pasas `K=5000` rompiendo latencia | Un Cross-Encoder **nunca puede inventar** documentos ausentes de `candidates[:K]`: audita primero `Recall@K` de Etapa 1 y acota `K` al presupuesto de latencia (`max_candidates`). |
| **2. Truncamiento ciego en `[CLS] query [SEP] doc [SEP]`** | Documento de 600 tokens + query de 60 tokens con `max_length=512` truncando por defecto o cortando la query | Usar truncamiento `only_second` (recortar solo el documento excedente, **jamás** amputar tokens de la `query`), para que la pregunta completa participe en la atención cruzada. |
| **3. Logits crudos vs. probabilidades y entradas degeneradas** | Cross-Encoder devuelve logits `[-4.2, -0.5, 3.1]`, `candidates=[]`, o dos chunks empatan en score | No filtrar con umbrales probabilísticos fijos sin aplicar `sigmoid`; ordenar por score descendente con **desempate determinista**, y soportar `candidates=[]` o `top_k <= 0` devolviendo `[]`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu sistema tiene un presupuesto de latencia de **150 ms** por búsqueda sobre **500,000 chunks**:
- Etapa 1 (BM25 + Denso RRF) tarda **18 ms** y logra `Recall@10 = 0.72`, `Recall@100 = 0.96`, `Recall@1000 = 0.98`.
- Etapa 2 (Cross-Encoder en batch) tarda **1.0 ms por candidato**.

Si el documento relevante en una consulta está en el puesto `#45` de Etapa 1, ¿qué configuración respeta el SLA y rescata el documento al Top-5?

- **A)** `Etapa 1 Top-10` -> `Cross-Encoder Top-5` (tarda `28 ms` y rescata el `#45`)
- **B)** `Etapa 1 Top-100` -> `Cross-Encoder Top-5` (tarda `~118 ms <= 150 ms`, incluye el `#45` y lo promueve con atención cruzada)
- **C)** `Etapa 1 Top-1000` -> `Cross-Encoder Top-5` (tarda `~1,018 ms` pero cabe cómodo en `150 ms`)
- **D)** Eliminar Etapa 1 y evaluar los `500,000` chunks directamente con el Cross-Encoder en `O(1)`

*(Respuesta correcta: **B**. En `A` el `#45` ni siquiera entra a Etapa 2; en `C` rompes el SLA por casi 7x. Abre ahora `week_04_advanced_retrieval/ps_037_rerank_retrieved_chunks/starter.py` y `week_04_advanced_retrieval/ps_073_cross_encoder_reranking/starter.py` en Antigravity o VS Code).*
