# Cápsula OpenMAIC (20 min): Espacios Vectoriales, Similitud Coseno y Top-K Denso (Paper 02: RAG)

- **Curso:** CS-480 · **Semana 3 (`week_03_retrieval_basics`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un sistema RAG desacopla la memoria paramétrica del LLM (congelada en pesos) de una memoria no paramétrica indexada por DPR/MIPS que puedes actualizar en caliente (*hot-swap*), pero su calidad depende de normalizar L2 para alinear producto punto con coseno, proteger vectores nulos y hacer `mean_pooling` respetando `attention_mask`.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_03_retrieval_basics/ps_004_calculate_embedding_similarity/starter.py`, `ps_005_top_k_semantic_search/starter.py` y `ps_006_generate_hf_embeddings/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo local (1 modelo cerrado, 5 frases limpias sin padding):
  LLM responde desde pesos (2023)       ──► Parece saberlo todo ✅
  dot(q, d) / mean(hidden_states)       ──► Orden aceptable en batch=1 ✅

En producción (datos vivos, lotes con padding, vectores degenerados):
  1) Solo memoria paramétrica           ──► 💥 Alucina o cita al presidente de hace 4 años
  2) dot(q, d) sin normalizar L2        ──► 💥 Documentos largos de norma gigante roban el Top-1
  3) last_hidden_state.mean(dim=1)      ──► 💥 Promedias 50 tokens <pad>: el vector cambia según el batch
  4) Vector nulo [0, 0, ...] en el índice──► 💥 0 / 0 = NaN -> np.argmax([0.9, NaN]) corona al NaN
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dividir la pizarra en dos cajas: **Memoria Paramétrica (`BART / LLM`: lenta de editar, alucina sin evidencia)** vs. **Memoria No Paramétrica (`Índice DPR/FAISS`: editable y auditable en vivo)**.
- Tachar `hidden.mean(dim=1)` y `q @ d` sin normalizar; escribir encima: **"Masked Mean Pooling -> L2 Norm -> Dot = Cosine -> Top-K"**.

### Guion de Voz (Profesor IA)
> "Un LLM entrenado en 2023 no sabe quién ganó la elección ayer ni qué cambió en tu API hoy: su memoria está congelada en pesos paramétricos. El paper fundador de RAG (Lewis et al., 2020) resolvió esto conectando una memoria no paramétrica intercambiable mediante Dense Passage Retrieval y búsqueda MIPS. Pero al llevar ese diseño a Python real en `ps_004`, `ps_005` y `ps_006`, tres bugs silenciosos arruinan el Top-K antes de generar una sola palabra: normas sin normalizar, divisiones `0/0` y promediar tokens `<pad>`."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Paper 02 (RAG) — Memoria Dual y Hot-Swapping

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    Q["Query x"] --> QE["Query Encoder BERTq(x)"]
    QE -->|"MIPS: d(z)^T q(x)"| IDX["Índice No Paramétrico (21M chunks Wikipedia / Hot-Swap)"]
    IDX -->|"Top-K z1..zk + p_eta(z|x)"| GEN["Generador Seq2Seq p_theta (Memoria Paramétrica)"]
    GEN -->|"RAG-Sequence: mismo z todo y"| OUT1["Respuesta coherente por pasaje"]
    GEN -->|"RAG-Token: distinto z por cada token y_i"| OUT2["Fusión multi-documento"]
```

### Analogía Clave y Hallazgos del Paper 02 (Lewis et al., 2020)
- **Chef experimentado vs. Recetario vivo en carpeta de anillas:**
  1. **Paramétrica (`p_θ`, BART) vs. No paramétrica (`p_η`, índice DPR/MIPS):** La paramétrica aporta fluidez y razonamiento; la no paramétrica aporta hechos legibles, citables y actualizables sin reentrenar un solo peso.
  2. **Hot-Swapping del índice (Experimento 82 líderes mundiales, §4.5):** Sin tocar pesos de BART/DPR, solo cambiando el índice de Wikipedia (dic 2016 vs. dic 2018), RAG acierta **70%** (índice 2016 con líderes 2016) y **68%** (índice 2018 con líderes 2018), frente a apenas **12%** y **4%** cuando el índice está desfasado.
  3. **RAG-Sequence vs. RAG-Token (y límites del retriever):** *RAG-Sequence* fija un mismo documento `z` para toda la respuesta `y`; *RAG-Token* cambia de documento `z` en cada token `y_i` (útil para combinar hechos de varios pasajes; ambos coinciden si la salida es 1 token, como en FEVER). Ojo: en claims centrados en entidades (FEVER) **RAG-BM25** supera al retriever denso, y en tareas poco factuales el retriever puede sufrir **colapso** (*retriever collapse*): devolver siempre los mismos docs y hacer que el generador ignore `z`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Álgebra Vectorial, `mean_pooling` y Debate

### Visual Comparativo en Pizarra
```text
1) Masked Mean Pooling en Hugging Face (B=2, T=4, H=2):
   Frase corta (2 tokens reales + 2 <pad>):  attention_mask = [1, 1, 0, 0]
   last_hidden_state[0] = [[2.0, 0.0], [4.0, 2.0], [9.0, 9.0], [9.0, 9.0]]  (<-- <pad> != 0!)
   ❌ Ingenuo .mean(dim=1) : ( [2,0] + [4,2] + [9,9] + [9,9] ) / 4 = [6.0, 5.0]  💥 Contaminado!
   ✅ Con attention_mask   : ( [2,0]*1 + [4,2]*1 + 0 + 0 ) / 2     = [3.0, 1.0]  ✅ Invariante al batch!

2) Coseno vs. Dot Product (q = [1.0, 0.0]):
   d1 = [10.0, 10.0] (ángulo 45°) ──► dot = 10.0  | cos = 10 / (14.14 * 1) = 0.707
   d2 = [ 2.0,  0.0] (ángulo  0°) ──► dot =  2.0  | cos =  2 / (2.00  * 1) = 1.000 ✅
   Solo si ‖u‖₂ = ‖v‖₂ = 1 (L2-normalizados):  dot(u, v) == cosine(u, v)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué implementar `mean_pooling` con `attention_mask` si el embedding de `<pad>` debería valer cero? ¡Y en FAISS o NumPy, por qué normalizar L2 si multiplicar `docs @ query` directo ya ordena los documentos iguales?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `<pad>` NO vale cero en un Transformer:** Las capas *self-attention* y *LayerNorm* producen vectores no nulos en todas las posiciones. Si promedias con `.mean(dim=1)`, una query de 3 tokens metida en un batch con un documento de 128 tokens queda diluida por 125 vectores `<pad>` — ¡el mismo texto produce embeddings distintos según qué otro texto vaya en el batch! Con `mask = attention_mask.unsqueeze(-1).float()`, sumas solo los tokens reales y divides por `mask.sum(dim=1).clamp(min=1e-9)`.
  2. **Por qué `dot != cosine` sin normalizar L2:** Como muestra la traza en pizarra, un vector largo `d1 = [10, 10]` (45° de error) logra `dot = 10.0` y derrota a `d2 = [2, 0]` (0°, dirección idéntica, `dot = 2.0`). Al aplicar `F.normalize(emb, p=2, dim=1)` (o dividir por `‖v‖₂`), todos viven en la hiperesfera unitaria y **MIPS (dot product) se vuelve equivalente exacto a similitud coseno**.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `<pad>` en `mean_pooling` o máscara toda en ceros** | Batch mixto (`len=2` y `len=64`) o `attention_mask = [0, 0, 0]` | Multiplicar `last_hidden_state * mask` antes de sumar, usar `clamp(min=1e-9)` en el denominador para evitar `0/0 = NaN`, y ejecutar bajo `model.eval()` + `torch.no_grad()`. |
| **2. Vector de norma cero o scores con `NaN` en `ps_004` / `ps_005`** | `query = [0.0, 0.0, 0.0]` o chunk vacío con embedding nulo en `docs` | La similitud coseno segura debe devolver `0.0` sin lanzar `RuntimeWarning` ni `NaN` (recuerda que `np.argsort` coloca `NaN` al final/inicio rompiendo el Top-K). |
| **3. `k <= 0`, `k > len(docs)` o índice desfasado / colapso en RAG** | `top_k_search(query, docs, k=50)` con `len(docs)=4`, o índice viejo (2016 vs. 2018) | Clamping limpio `k = min(k, len(docs))`, devolver `[]` si `k <= 0` o corpus vacío, y auditar que el retriever no colapse ni use un índice desfasado (donde RAG cae de 70%/68% a 12%/4%). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes estos 2 cálculos antes de abrir el IDE:
1. En `ps_006`: `last_hidden_state[0] = [[3.0, 0.0], [1.0, 4.0], [8.0, 8.0]]` con `attention_mask[0] = [1, 1, 0]`.
2. En `ps_004` / `ps_005`: `query = [1.0, 0.0]`, `d_A = [5.0, 5.0]`, `d_B = [1.0, 0.0]`, `d_C = [0.0, 0.0]`.

¿Qué vector sale de `mean_pooling` antes de normalizar L2, y cuál es el Top-1 por similitud coseno segura?

- **A)** `mean_pooling = [4.0, 4.0]` (promedio de 3 filas); Top-1 = `d_A` porque `dot(q, d_A) = 5.0`
- **B)** `mean_pooling = [2.0, 2.0]` (solo `mask == 1`); Top-1 = `d_B` (`cos=1.0`, `d_A=0.707`, `d_C=0.0`)
- **C)** `mean_pooling = [2.0, 2.0]`; `d_C` genera `NaN` y gana `np.argmax`
- **D)** En RAG (Paper 02), cambiar el índice de Wikipedia de 2016 a 2018 obliga a reentrenar los 406M parámetros de BART

*(Respuesta correcta: **B**: `(3+1)/2 = 2.0` y `(0+4)/2 = 2.0`; `cos(q, d_B) = 1.0 > cos(q, d_A) ≈ 0.707 > cos(q, d_C) = 0.0`. Abre ahora `week_03_retrieval_basics/ps_004_calculate_embedding_similarity/starter.py`, `ps_005_top_k_semantic_search/starter.py` y `ps_006_generate_hf_embeddings/starter.py` en Antigravity o VS Code).*
