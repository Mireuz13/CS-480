# Cápsula 4 (20 min) — Árboles Jerárquicos RAPTOR, GraphRAG y RAG sin Vectores (`Jev`)

- **Semana:** 6 · `week_06_agentic_graph_rag`
- **Laboratorios:** `ps_124_raptor_hierarchical_tree`, `ps_125_graphrag_community_merge`, `mp04b_vectorless_rag_on_jev`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: Cuando el `Top-5` Vectorial es Ciego Globalmente

```text
Pregunta ejecutiva del CEO sobre un libro / wiki de 400 documentos:
  "¿Cuáles son los 4 temas de riesgo sistémico que cruzan toda la empresa este año?"

❌ RAG vectorial clásico Top-5:
   Trae 5 fragmentos puntuales aislados sobre un único servidor caído.
   ¡Ningún chunk individual resume los 4 temas transversales de 400 documentos! 💥

¿Y cuándo ni siquiera necesitas embeddings pesados?
   Corpus estructurado por secciones/títulos con jerga exacta (como Jev / runbooks, mp04b):
   ──► RAG sin vectores (BM25 + jerarquía de árbol de secciones) gana en simplicidad y latencia!
```

**Hoy aprendemos:** Subir la abstracción con **árboles recursivos RAPTOR** (búsqueda colapsada en todos los niveles, `ps_124`), extraer **comunidades en grafos GraphRAG** con respuestas map-reduce (`ps_125`), y construir **RAG sin vectores** aprovechando estructura + BM25 (`mp04b`).

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Dos Arquitecturas Globales en Pizarra

```mermaid
flowchart TB
    subgraph R["RAPTOR Collapsed Tree (ps_124)"]
        L0["Nivel 0 (Hojas): chunks originales"] --> C["Clustering por similitud"] --> L1["Nivel 1: resúmenes de clusters"] --> L2["Nivel 2: resumen raíz"]
        Q1["Query"] -.->|"Busca simultáneamente en Nivel 0 + 1 + 2"| ALL["Pool colapsado unificado"]
    end
    subgraph G["GraphRAG Map-Reduce (ps_125)"]
        E["Entidades y relaciones duplicadas"] --> M["Merge / Canonicalización de grafo"] --> COM["Comunidades + Resúmenes"]
        COM --> MAP["Map: respuestas parciales puntuadas"] --> RED["Reduce: síntesis global coherente"]
    end
```

**Analogía de Sistemas:**
- **RAPTOR** es como tener resúmenes ejecutivos de cada capítulo y de todo el libro guardados en el **mismo índice** que los párrafos originales (*collapsed tree*): si preguntas un detalle puntual acierta una hoja (Nivel 0); si preguntas la tesis general acierta un resumen superior (Nivel 1/2).
- **GraphRAG** arma primero el **organigrama limpio del sistema** (fusionando alias repetidos `"AuthSvc"` y `"auth-service"`), agrupa por equipos/comunidades, y luego hace **Map-Reduce** sobre los reportes de cada comunidad para responder preguntas globales.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Collapsed Tree vs. Traversal y Debate con Mateo

### Visual Comparativo en Pizarra
```text
1) RAPTOR: Collapsed Tree (Sarthi et al.) vs. Tree Traversal nivel-a-nivel:
   - Tree Traversal: baja solo por 1 rama top-k desde Nivel 2 -> Nivel 1 -> Nivel 0.
     💥 Si un detalle concreto estaba en otra rama, nunca lo ves!
   - Collapsed Tree (ps_124): aplana TODOS los nodos (Nivel 0 + 1 + 2) en un solo ranking coseno
     respetando presupuesto de tokens! ✅ Capta tanto detalles finos como resúmenes altos!

2) GraphRAG (ps_125): Sin Canonicalización de Entidades vs Con Merge:
   ❌ Sin merge: nodos separados "K8s", "Kubernetes", "kubernetes-cluster" ──► Grafo fragmentado!
   ✅ Con merge: clave normalizada + unión de aristas ponderadas (deduplicadas) + detección de comunidades!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si `RAPTOR` resume chunks en Nivel 1 y Nivel 2, ¡qué peligroso poner los resúmenes y las hojas en la misma bolsa! ¿Y en `mp04b`, cómo puede un RAG **sin vectores** (`vectorless`) competir con embeddings cuando busca pasajes?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué *Collapsed Tree* en `RAPTOR` funciona (y cuál es su salvaguarda):** En los experimentos del paper original, *Collapsed Tree* supera consistentemente al *Tree Traversal* porque no queda atrapado en errores de enrutamiento temprano en Nivel 2. Su salvaguarda es mantener **presupuesto de tokens**, evitar duplicar información idéntica (no devolver padre resumen si solo pedían un hecho específico cubierto por su hoja o viceversa según presupuesto) y marcar claramente en cada nodo su `level` para trazabilidad.
  2. **Cómo funciona `Vectorless RAG on Jev` (`mp04b`):** En documentos técnicos bien estructurados (árbol de encabezados Markdown/HTML, referencias cruzadas, nombres de símbolos, código), **BM25 + puntuación de jerarquía de secciones (título padre + subtítulo) + navegación por árbol de documento** supera o iguala a embeddings genéricos con **cero costo de GPU de embedding, 0% embedding drift y 100% explicabilidad**!

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Bucle o convergencia vacía al construir árbol RAPTOR (`ps_124`)** | Corpus de 3 nodos ya indivisible (`num_nodes <= cluster_size`) o clustering con clusters unitarios | Detener la recursión de niveles limpiamente cuando el número de clusters ya no se reduce (`len(next_level) >= len(curr_level)` o `<= min_cluster_threshold`), evitando bucle infinito. |
| **2. Entidades duplicadas por mayúsculas/espacios y auto-loops en GraphRAG (`ps_125`)** | `"OpenAI"`, `"openai"`, `"OpenAI Inc."` o arista `(A -> A)` duplicada 4 veces | Aplicar **canonicalización de nodos**, fusionar pesos/descripciones de aristas idénticas `(src, rel, dst)`, ignorar auto-bucles triviales salvo indicación, y **filtrar respuestas map de relevancia 0** antes del Reduce. |
| **3. Sesgo de longitud en Vectorless RAG (`mp04b`)** | Sección apéndice gigante repite `"timeout"` 20 veces frente a sección corta con título exacto `"Timeout Configuration"` | Usar normalización BM25 (`b=0.75` sobre `dl / avg_dl`) + **peso estructural por coincidencia en jerarquía/encabezado**, no conteo crudo de términos. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Auditas un árbol **RAPTOR (`ps_124`)** con presupuesto de **`150` tokens** bajo estrategia **Collapsed Tree**, y tienes estos 4 nodos disponibles ordenados por similitud coseno con la pregunta global:
1. `node_L1_summary_A` (`level=1`, `tokens=60`, `sim=0.92`)
2. `node_L0_leaf_3` (`level=0`, `tokens=50`, `sim=0.87`)
3. `node_L1_summary_B` (`level=1`, `tokens=55`, `sim=0.84`)
4. `node_L0_leaf_1` (`level=0`, `tokens=40`, `sim=0.75`)

¿Qué nodos selecciona Collapsed Tree dentro del presupuesto de `150` tokens?

- **A)** Solo nodos de `level=0` (`leaf_3`, `leaf_1`) porque RAPTOR nunca mezcla niveles en una búsqueda
- **B)** **`node_L1_summary_A` (60) + `node_L0_leaf_3` (50) = 110 tokens**, y rechaza `summary_B` (`165 > 150`) — o agrega `leaf_1` (`110 + 40 = 150`) si se permite relleno greedy dentro del presupuesto; mezclando niveles L1 y L0 por similitud global
- **C)** Solo el nodo raíz de `level=2` siempre que existan resúmenes
- **D)** Excede el presupuesto a `165` tokens para no partir `summary_B`

*(Respuesta correcta: **B**. Abre ahora `week_06_agentic_graph_rag/ps_124_raptor_hierarchical_tree/starter.py`, `ps_125_graphrag_community_merge/starter.py` y luego integra `mp04b_vectorless_rag_on_jev/starter.py`).*
