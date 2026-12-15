# Cápsula 2 (20 min) — Parent-Document (Small-to-Big) y Corte por Frontera Semántica

- **Semana:** 6 · `week_06_agentic_graph_rag`
- **Laboratorios:** `ps_120_parent_document_small_to_big`, `ps_121_semantic_boundary_chunking`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: La Paradoja del Tamaño del Chunk

```text
Si cortas chunks GIGANTES (1,500 tokens):
  🔍 Embeddings borrosos (mezclan 5 temas distintos -> mala precisión de búsqueda!)

Si cortas chunks MINÚSCULOS (80 tokens):
  🔍 Embeddings ultra-nítidos (encuentran la frase exacta!)
  💥 PERO al pasárselo al LLM falta el párrafo vecino con la condición "EXCEPTO en plan Legacy"!

Y si cortas cada 500 caracteres fijos (Fixed-size chunking):
  💥 Cortas a la mitad tablas, condiciones legales o listas de pasos en el peor lugar!
```

**Hoy aprendemos:** Dos armas quirúrgicas de arquitectura documental: buscar en **hijos pequeños** y devolver el **padre completo** (*Small-to-Big*, `ps_120`), y detectar caídas de similitud entre oraciones contiguas para cortar **donde cambia el tema** (`ps_121`).

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Small-to-Big y Valles de Similitud Semántica

```mermaid
flowchart TB
    subgraph S1["Small-to-Big (ps_120)"]
        P["Parent Doc / Sección (600 tokens)"] --> C1["Child 1 (80 tok): hit 0.94"]
        P --> C2["Child 2 (80 tok): hit 0.89"]
        C1 & C2 -.->|"Map parent_id + max/top score + deduplica!"| R["Devolver Parent P una sola vez"]
    end
    subgraph S2["Semantic Boundary Chunking (ps_121)"]
        O["Oraciones S1..S6 con embeddings"] --> D["cos(S_i, S_{i+1})"]
        D -->|"Si cos < umbral o percentil bajo"| CUT["¡CORTE DE CHUNK! (Cambio real de tema)"]
    end
```

**Analogía de Sistemas:** Un índice de libro (*child chunk*) ocupa una sola línea hiper-específica (`"OOMKilled -> pág. 142"`), pero cuando la buscas no lees solo esa línea: abres el **capítulo completo** (`parent_id=cap_4`) para leer las advertencias y excepciones. Y los capítulos se separan por cambio de tema, no cada 23 líneas exactas con tijera ciega.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate con Mateo

### Visual Comparativo en Pizarra
```text
1) Small-to-Big Deduplication (ps_120):
   Child hits: [P1_c1(0.95), P1_c2(0.92), P1_c3(0.88), P2_c1(0.85)]
   ❌ Bug ingenuo: devolver [P1, P1, P1, P2] -> 3 copias de P1 queman el contexto!
   ✅ Correcto  : agrupar por parent_id, score(P) = max(child_scores) -> devolver [P1(0.95), P2(0.85)]

2) Semantic Boundary Cuts (ps_121, 5 oraciones):
   Sims adyacentes: [s0-s1: 0.91, s1-s2: 0.88, s2-s3: 0.18, s3-s4: 0.85]
   Percentil 25 / umbral 0.50: caída en (s2 -> s3 = 0.18) ──► Split en [s0,s1,s2] | [s3,s4]!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si al buscar `Top-4` hijos en `ps_120` tres pertenecen al padre `P1`, ¿por qué no simplemente sumar los scores `0.95 + 0.92 + 0.88` para dar al padre más completo aún más ventaja, o usar solo `similarity < 0.50` fijo en `ps_121`?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `sum` castiga documentos concisos (`ps_120`):** Un documento padre de 20 páginas con 30 chunks repetitivos sumaría 30 scores mediocres de `0.3` y derrotaría a una especificación quirúrgica de 1 párrafo con `0.98` en un solo child! Usar `max` (o *max + pequeño bonus acotado*) mide **calidad de coincidencia real** y garantiza **deduplicación estricta por `parent_id`**.
  2. **Por qué límite duro `max_chunk_tokens` acompaña al corte semántico (`ps_121`):** Si un texto homogéneo sobre el mismo tema tiene 40 oraciones todas con `cos(S_i, S_{i+1}) = 0.85`, ningún valle dispararía corte y generarías un mega-chunk que desborda el límite de contexto. Combinamos **detección de valles** (umbral / percentil adaptativo) con **cota máxima obligatoria** y **protección contra huérfanos minúsculos**.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Duplicación silenciosa de Padres al mapear múltiples Children (`ps_120`)** | Los `Top-5` child chunks apuntan 4 veces al `doc_A` y 1 vez al `doc_B` | **Deduplicar por `parent_id` conservando la mayor puntuación** (`max` child score) y el fragmento hijo más relevante en metadata de auditoría. |
| **2. Child huérfano cuyo `parent_id` ya fue borrado del almacén (`ps_120`)** | Índice vectorial conserva `child_7` pero `parent_store` no tiene `parent_99` | No lanzar `KeyError` ni inventar padre: omitir huérfanos explícitamente (o registrar métrica/alerta de inconsistencia de índice) sin romper el lote válido. |
| **3. Texto uniforme sin caídas semánticas o micro-chunks de 1 palabra (`ps_121`)** | 12 oraciones del mismo tema (`cos ≈ 0.88`) o una caída tras una sola palabra `"Nota:"` | Imponer **tamaño máximo de chunk** (`max_sentences` / `max_chars` / `max_tokens`) para partir bloques homogéneos largos, y respetar **`min_chunk_sentences`** antes de permitir un corte semántico. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Un sistema `ps_120` recupera estos 4 child chunks en orden de similitud coseno:
- `c1` (`parent="P_billing"`, `score=0.94`)
- `c2` (`parent="P_billing"`, `score=0.91`)
- `c3` (`parent="P_billing"`, `score=0.88`)
- `c4` (`parent="P_sla"`, `score=0.83`)
y otro `parent="P_legacy"` tuvo `c5` con `score=0.79`. Pides `top_k_parents = 2`.

Y simultáneamente en `ps_121`, tienes 4 oraciones consecutivas con similitudes de transición `[0.90, 0.12, 0.87]` y `threshold = 0.45`:

- **A)** `ps_120` devuelve `[P_billing, P_billing]` (`top_k=2` slots ocupados); `ps_121` no corta nada porque `0.90 > 0.45`
- **B)** `ps_120` devuelve **`[P_billing (score=0.94), P_sla (score=0.83)]`** deduplicados; `ps_121` corta justo entre `s1` y `s2` (donde `cos = 0.12 < 0.45`) generando **`[[s0, s1], [s2, s3]]`**
- **C)** `ps_120` suma los scores de `P_billing` (`2.73`) y deja fuera `P_sla` por un límite interno
- **D)** `ps_121` descarta `s2` porque su similitud con `s1` fue baja

*(Respuesta correcta: **B**. Abre ahora `week_06_agentic_graph_rag/ps_120_parent_document_small_to_big/starter.py` y `week_06_agentic_graph_rag/ps_121_semantic_boundary_chunking/starter.py`).*
