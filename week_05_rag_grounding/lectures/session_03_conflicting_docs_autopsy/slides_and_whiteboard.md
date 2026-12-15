# Cápsula OpenMAIC (20 min): Resolución de Documentos Contradictorios y Autopsia de RAG Roto

- **Curso:** CS-480 · **Semana 5 (`week_05_rag_grounding`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Cuando dos documentos se contradicen nunca se promedian mentiras: se resuelve jerárquicamente por `autoridad -> timestamp -> reporte transparente del conflicto`; y cuando un RAG falla sin lanzar excepciones, se ejecuta una autopsia en 5 estaciones para cazar chunking sin overlap, embedding mismatch, post-filtering, vectores sin normalizar y top-k perdido en el medio.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_05_rag_grounding/ps_079_resolve_conflicting_documents/starter.py` y `ps_009_fix_broken_rag_system/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo con corpus pequeño y estático:
  1 pregunta -> 1 doc vigente -> FAISS devuelve el ganador -> Todo funciona ✅

En producción (corpus vivo, multi-tenant, PyTorch + vector store):
  1) Conflicto silencioso (ps_079) ──► Doc 2022 ("límite 500 USD") + Doc 2025 ("1,200 USD")
                                       LLM "concilia" inventando: "entre 500 y 1,200 USD" 💥
  2) RAG "vivo" pero ciego (ps_009)──► 0 excepciones en Python, pero devuelve [] o basura:
     • chunk sin overlap parte hechos • embedding mismatch • post-filtering vacía Top-K
     • vector sin norma L2            • evidencia sepultada en el medio del prompt
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Tachar `"El promedio de 500 y 1,200 es 850"` y escribir: **"Autoridad > Frescura (Timestamp) > Reporte Explícito de Conflicto"**.
- Dibujar un **escalpelo forense** numerado del `1` al `5` sobre el pipeline RAG (`Chunk -> Embed -> Filter -> Score/Norm -> Prompt Packing`).

### Guion de Voz (Profesor IA)
> "Un sistema RAG en producción rara vez explota con un traceback limpio: muere en silencio. Primero, cuando el índice mezcla borradores viejos con políticas vigentes (como pasó en el experimento de actualización temporal 2016 vs. 2018 del Paper 02 o el caso `ISSUP=Contradictory` de Rory Tapner en Paper 03), el generador inventa compromisos falsos. Segundo, en PyTorch y vector stores, cinco bugs silenciosos pueden dejar tu pipeline devolviendo resultados vacíos o aleatorios sin lanzar un solo error. Hoy aprendemos a arbitrar conflictos (`ps_079`) y a realizar la autopsia completa de un RAG roto (`ps_009`)."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Árbol de Conflictos y Mapa Forense de 5 Fallos

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart TD
    subgraph A["Resolucion de Conflictos (ps_079)"]
        C1["Docs D en conflicto"] --> C2{"Difiere Autoridad?"}
        C2 -->|"Si"| W1["Gana mayor autoridad (Oficial > Borrador)"]
        C2 -->|"Empate"| C3{"Difiere Timestamp?"}
        C3 -->|"Si"| W2["Gana doc mas reciente + nota historica"]
        C3 -->|"Empate / Sin fecha"| W3["Reporte transparente [doc_A] vs [doc_B]"]
    end
    subgraph B["Autopsia 5 Estaciones (ps_009)"]
        F1["1. Chunking sin overlap"] --> F2["2. Embedding mismatch / eval / mask"]
        F2 --> F3["3. Post-filtering tras top_k"]
        F3 --> F4["4. Vector sin L2 norm"]
        F4 --> F5["5. Top-K perdido en el medio"]
    end
```

### Analogía Clave
- **Juez de archivo histórico (`ps_079`) + Osciloscopio etapa por etapa (`ps_009`):**
  1. **Arbitraje sin promediar (`ps_079`):** En **Paper 02 §4.5** el índice de 2016 vs. 2018 cambiaba quién era presidente (caída de `70%` a `4%` si mezclas épocas), y en **Paper 03 Tabla 7** el crítico marca `Contradictory` cuando un texto dice *"CEO desde 2010"* frente a *"renunció en 2015"*. Jamás sintetices un promedio falso: ordena por **autoridad**, desempata por **timestamp**, o expón la contradicción citando ambas fuentes.
  2. **Las 5 estaciones de autopsia (`ps_009`):** Nunca culpes al LLM antes de auditar en orden: **(1) Chunking** (¿cortó la frase sin overlap?), **(2) Embeddings** (¿mismo encoder en `eval()` y con `attention_mask`?), **(3) Filtrado** (¿pre-filter antes de `top_k` o post-filter que devuelve `[]`?), **(4) Métrica vectorial** (¿normalización L2 para que `dot == cosine`?), y **(5) Packing** (¿quedó el ganador en el valle *Lost in the Middle*?).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza Forense en Pizarra y Debate con Sofía

### Visual Comparativo en Pizarra
```text
1) Arbitraje ps_079 ("¿Cuál es el SLA de respuesta?"):
   doc_1: source="wiki_interna"    (auth=2), date="2025-02-10" -> "SLA es 24h"
   doc_2: source="politica_legal"  (auth=1), date="2024-06-01" -> "SLA es 4h"
   doc_3: source="politica_legal"  (auth=1), date="2025-01-15" -> "SLA es 2h"
   ✅ Ganador: doc_3 (auth=1 vence a auth=2 aunque doc_1 sea mas nuevo; 2025-01-15 vence a 2024-06-01)
   ❌ Error fatal: promediar (24+4+2)/3 = 10h, o tomar doc_1 solo por fecha ignorando autoridad!

2) Autopsia ps_009 (Post-filtering en tenant="acme", 100 docs = 95 "public" + 5 "acme"):
   ❌ Post-filter: top_k(3) global = [pub_1, pub_2, pub_3] -> filter(tenant=="acme") -> [] 💥
   ✅ Pre-filter : filter(tenant=="acme") -> [5 docs] -> top_k(3) -> [acme_1, acme_2, acme_3] ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si `doc_A` y `doc_B` tienen la misma autoridad y fecha pero dicen `14 días` y `30 días`, ¿por qué no elegir el que tenga mayor similitud coseno con la pregunta, o responder `~22 días`? ¡Y en PyTorch (`ps_009`), si mi query encoder y mi document encoder devuelven ambos dimensión `768`, siguen estando en el mismo espacio, no?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué ni el promedio ni el coseno resuelven conflictos empates (`ps_079`):** El promedio (`22 días`) es una alucinación pura con `ISSUP = no support`. Y el score coseno mide **similitud lexical/tópica**, no vigencia ni veracidad: un documento obsoleto que repite exactamente las palabras de la pregunta suele obtener mayor coseno que la enmienda vigente. Ante empate real sin desempate verificable, reporta explícitamente ambos reclamos con sus `[doc_id]` y metadatos.
  2. **Por qué dos encoders `768`-D distintos son ruido aleatorio (`Embedding Mismatch`):** Aunque ambos vectores midan `768`, cada modelo (`BERT`, `Contriever`, `MiniLM`, o incluso el mismo modelo con `dropout` activo en `model.train()`) aprendió rotaciones y escalas latentes incompatibles. Multiplicar `q_modeloA @ d_modeloB` produce puntajes arbitrarios, igual que medir temperatura en Celsius y compararla numéricamente con presión en Pascales.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Consulta histórica vs. vigencia + `timestamp=None` (`ps_079`)** | Query: `"¿Quién fue CEO en 2012?"` con docs de `2010` y `2015`; o un doc sin fecha (`None`) frente a `"2025-01-01"` | El `timestamp` más reciente gana para estado actual, **no** para preguntas ancladas a una fecha pasada; además, parsear fechas con comparadores seguros para que `timestamp=None` nunca lance `TypeError` al ordenar y quede por debajo de fechas explícitas. |
| **2. Post-filtering vacío y `Top-K` perdido en el medio (`ps_009`)** | Corpus con 98% docs públicos y 2% del tenant objetivo (`k=5`), o 15 docs donde el ganador cayó en índice `7` | Aplicar **pre-filtering** (o filtro sobre máscara booleana previa al `topk` en PyTorch) para garantizar `k` candidatos del tenant; y tras el ranking, reordenar hacia extremos (`[1, 3, ..., 4, 2]`, Paper 01) acotando el contexto. |
| **3. Modo `model.train()`, falta de overlap y vector sin normalizar (`ps_009`)** | Dropout activo en inferencia, chunking con `overlap=0` partiendo una cifra clave en la frontera, y `q @ d` con norma `[1.0]` vs `[25.0]` | Forzar `model.eval()` + `torch.no_grad()` + masked `mean_pooling`, usar `overlap > 0` para no partir hechos en fronteras, y aplicar `F.normalize(..., p=2, dim=-1)` con protección para norma cero (evitando `NaN`). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Auditas dos incidencias simultáneas antes de abrir el IDE:
1. En `ps_079`, ante `"¿Cuál es el límite de gasto actual?"` recibes:
   - `doc_A` (`autoridad=2` blog interno, `2025-03-01`, coseno `0.91`): `"500 USD"`
   - `doc_B` (`autoridad=1` política oficial, `2024-10-01`, coseno `0.78`): `"300 USD"`
   - `doc_C` (`autoridad=1` política oficial, `2025-02-01`, coseno `0.74`): `"400 USD"`
2. En `ps_009`, tu retriever PyTorch devuelve `[]` al buscar con `tenant="finanzas"` usando `top_k=5`, y cuando quitas el filtro, el mismo texto produce embeddings distintos en dos ejecuciones seguidas.

¿Qué decisiones y diagnósticos son exactos?

- **A)** `ps_079` elige `doc_A` (`0.91` y fecha más nueva) o promedia `400 USD`; `ps_009` solo tiene un bug de `overlap=0`
- **B)** `ps_079` elige `doc_C` (`400 USD`, máxima autoridad `1` y fecha más reciente dentro de esa autoridad, nunca promedia); `ps_009` sufre **post-filtering** (vacía el Top-5) más **modo `model.train()` con dropout activo**
- **C)** `ps_079` elige `doc_B` porque `cos(0.78) > cos(0.74)`; `ps_009` necesita aumentar `k` a `100` en lugar de usar pre-filtering
- **D)** `ps_079` descarta `doc_B` y `doc_C` por tener coseno menor a `0.85`

*(Respuesta correcta: **B**. Abre ahora `week_05_rag_grounding/ps_079_resolve_conflicting_documents/starter.py` y `week_05_rag_grounding/ps_009_fix_broken_rag_system/starter.py` en Antigravity o VS Code).*
