# Estación 2 — Decisión de Arquitectura / Trade-offs (15 min)

- **Prueba:** `exam_03_context_retrieval` (Semanas 2 + 3)
- **Foco:** Presupuesto de contexto (8K), *KV/Prompt Caching*, frescura diaria (Paper 02: *RAG* vs. *fine-tuning* paramétrico), degradación en `U` (Paper 01: *Lost in the Middle*) y latencia híbrida (< 120 ms).

## Escenario de Producción

Estás diseñando el backend de respuestas técnicas para una plataforma B2B con **3,000,000 consultas/mes** (~**100 req/s pico**). El corpus documental asciende a **5,000,000 documentos** fragmentados en **20,000,000 chunks** de ~**150 tokens** promedio, e incluye tanto texto explicativo como códigos exactos de error y SKUs.

**Dinámica de conocimiento (Paper 02 — *RAG*, Lewis et al.):**
El **2–3% del corpus cambia diariamente** (**100,000–150,000 documentos/día**: precios, incidentes activos, políticas y changelogs). El negocio exige que cualquier documento actualizado quede reflejado en las respuestas en **< 1 hora** sin degradar el conocimiento previo ni detener el servicio.

**Restricciones de Ventana (8K = `8,192` tokens) y Presupuesto:**
- `system_prompt` + definiciones de herramientas (estáticos, idénticos entre turnos): **1,600 tokens**
- Historial conversacional acotado: **1,500 tokens**
- Consulta del usuario + metadata dinámica (`timestamp`, `user_id`): **200 tokens**
- Reserva obligatoria de generación (`max_output_tokens` + margen de framing): **1,092 tokens**
- **Presupuesto neto máximo para evidencia recuperada:** $8{,}192 - (1{,}600 + 1{,}500 + 200 + 1{,}092) = \mathbf{3{,}800\text{ tokens}}$.

**Tarifas del LLM:** `\$0.20 / 1M` tokens de entrada *uncached* y `\$0.04 / 1M` tokens con *KV-Cache Hit* (80% de descuento cuando el prefijo desde el token 0 coincide).

**SLAs Duros de Producción:**
1. **Latencia retrieval + rerank p95 < 120 ms.**
2. **Cero desbordamiento de la ventana `8,192` tokens** (sin amputar `system_prompt` ni `max_output_tokens`).
3. **Presupuesto mensual de input tokens LLM <= \$2,500 USD/mes** para 3,000,000 consultas/mes.
4. **Frescura < 1 hora** sobre cambios diarios y **precisión robusta sin caída en el valle medio** (Paper 01 — *Lost in the Middle*: con 30 chunks, `GPT-3.5-Turbo` cae hasta ~22 puntos porcentuales en posiciones medias, rindiendo por debajo del *closed-book*).

## Alternativas de Diseño a Evaluar

- **Diseño A — Fine-Tuning Paramétrico Diario (LoRA/SFT Nocturno, Sin Índice RAG):**
  Entrenar un adaptador LoRA cada madrugada con los 100k–150k documentos nuevos/modificados para almacenar el conocimiento directamente en los pesos del modelo (*closed-book* paramétrico). Elimina por completo el motor de búsqueda (`0 ms` de retrieval) y envía al LLM únicamente `[system_prompt estático + historial + query]` (`3,300` input tokens).

- **Diseño B — RAG Brute-Force de Contexto Largo (`Top-100` -> Cross-Encoder Pesado -> `Top-30` Chunks Descendentes):**
  Mantener índices BM25 + FAISS actualizados cada 15 min, recuperar `Top-100` candidatos, reordenar los **100** pares con un Cross-Encoder grande en GPU (`~280 ms` p95) e inyectar los **`Top-30` chunks (~4,500 tokens)** en orden descendente `[1, 2, ..., 30]` en el prompt (recortando historial con `history[-N:]` cuando supere `8,192` tokens).

- **Diseño C — RAG Híbrido con *Hot-Swap* Incremental + RRF + Rerank Acotado + *Edge-Ordering* (`Top-8` Únicos):**
  Ejecutar **BM25** incremental + **FAISS HNSW** con segmento delta *hot-swappable* cada 10–15 min (`~25 ms` en paralelo), fusionar `Top-50` por rama con **RRF (`k=60`)** colapsando duplicados por `doc_id`, reordenar solo **`Top-20`** con un Cross-Encoder ligero (`~45 ms` p95), truncar a **`Top-8` chunks únicos (~1,200 tokens)** y ordenarlos hacia los extremos **`[1, 3, 5, 7, 8, 6, 4, 2]`** dentro de un prompt con prefijo estático desde el token 0 (`[system_prompt] -> [historial] -> [evidencia] -> [metadata + query]`).

## Consigna (15 min)

Para **cada** arquitectura (**A**, **B** y **C**), responde exactamente en **3 bullets concisos** respaldados por cálculos explícitos (tokens en ventana 8K, latencia, costo mensual en USD, frescura y efecto Paper 01 / Paper 02):

1. **Qué gana:** Ventaja concreta en latencia, simplicidad, cobertura de retrieval, costo o frescura.
2. **Qué sacrifica:** Costo oculto en tokens, dinero, memoria paramétrica, degradación U-shaped o complejidad operacional.
3. **Cuándo falla:** Umbral cuantitativo o escenario exacto bajo el cual viola alguno de los 4 SLAs.

Cierra con una **recomendación cuantitativa** (3–4 líneas) eligiendo la arquitectura ganadora y detallando qué salvaguarda requiere para consultas que sí necesiten sintetizar > 8 documentos o mantener el p95 bajo 120 ms conforme crece el índice delta.
