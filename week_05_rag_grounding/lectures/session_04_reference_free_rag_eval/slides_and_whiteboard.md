# Cápsula OpenMAIC (20 min): Evaluación de Fidelidad RAG sin Respuesta de Referencia

- **Curso:** CS-480 · **Semana 5 (`week_05_rag_grounding`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *En producción no existe respuesta dorada (`y_gold`) para cada consulta; evaluamos la calidad mediante la Tríada RAG libre de referencia —`Context Relevance` (`ISREL`), `Groundedness / Faithfulness` (`ISSUP`) y `Answer Relevance` (`ISUSE`)— bloqueando alucinaciones paramétricas antes de integrar toda la semana en `mp04a_grounded_rag_system`.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_05_rag_grounding/ps_126_reference_free_rag_judge/starter.py` y `mp04a_grounded_rag_system/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En evaluación offline (benchmarks con dataset gold):
  (Query q, Answer a, y_gold)  ──►  Exact Match / ROUGE / F1 ✅

En producción (50,000 preguntas reales al día, CERO y_gold):
  Solo tienes la tripleta en vivo: (Query q, Contexto C, Answer a)
  Si intentas vigilar con una sola métrica:
    1) Solo Answer Relevance  ──► 💥 Alucinación elocuente (usa pesos, ignora C -> GR = 0.0!)
    2) Solo Groundedness      ──► 💥 Loro evasivo ("No sé" o cita trivial -> fiel, pero AR = 0.0!)
    3) Solo Context Relevance ──► 💥 Retriever acierta el chunk, pero el LLM lo contradice 💥
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar el **Triángulo de la Tríada RAG** con vértices `Query (q)`, `Contexto (C)` y `Respuesta (a)`, etiquetando las tres aristas: `Context Relevance`, `Groundedness (ISSUP)` y `Answer Relevance (ISUSE)`.
- Tachar `"Sin y_gold no se puede medir calidad"` y escribir: **"Auditoría de 3 aristas en vivo + Integración MP4A"**.

### Guion de Voz (Profesor IA)
> "Hasta ayer medíamos recuperación con `Recall@k` y `MRR` sobre conjuntos *gold* etiquetados por humanos. Pero cuando despliegas tu sistema en producción, los usuarios hacen preguntas nuevas cada segundo sin que exista una respuesta dorada con la cual comparar. ¿Cómo detectas regresiones o alucinaciones antes de que las vea el cliente? Usando la **Tríada RAG sin referencia** (`ps_126`): tres ejes ortogonales directamente emparentados con `ISREL`, `ISSUP` e `ISUSE` de Self-RAG que auditan el triángulo `(q, C, a)` y cierran el ciclo completo en `mp04a_grounded_rag_system`."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: La Tríada RAG (Paper 03) y Arquitectura de `mp04a`

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart TD
    subgraph TRIAD["Triada RAG Sin Referencia (ps_126)"]
        Q["Query q"] <-->|"1. Context Relevance (ISREL)"| C["Contexto C"]
        C <-->|"2. Groundedness / Faithfulness (ISSUP)"| A["Respuesta a"]
        A <-->|"3. Answer Relevance (ISUSE)"| Q
    end
    subgraph MP4A["Pipeline Integrado mp04a_grounded_rag_system (26 pasos)"]
        M1["Chunker + Provenance"] --> M2["Hibrido BM25 + Denso + RRF"]
        M2 --> M3["Gate Self-RAG + Conflictos"]
        M3 --> M4["Citas [doc_id] + Verificador / Abstencion"]
        M4 --> TRIAD
    end
```

### Analogía Clave y Mapeo Directo a Paper 03 (Self-RAG)
- **Tribunal de tres peritos independientes sin libro de soluciones:**
  1. **`Context Relevance` ($q \leftrightarrow C$, análogo a `ISREL`):** ¿Los pasajes recuperados en $C$ contienen información útil y limpia para responder $q$, sin saturar de relleno que provoque *Lost in the Middle*?
  2. **`Groundedness / Faithfulness` ($C \leftrightarrow a$, análogo a `ISSUP` y *FactScore*):** ¿Toda afirmación factual en $a$ está **estrictamente respaldada** por $C$? La regla de oro viene de la Tabla 11 del Paper 03: *jamás usar conocimiento externo del juez para dar por válida una afirmación no presente en la evidencia*.
  3. **`Answer Relevance` ($q \leftrightarrow a$, análogo a `ISUSE`):** ¿La respuesta $a$ responde directamente la pregunta $q$ de forma completa y vigente? (En Tabla 12 del Paper 03, responder quién fue Primer Ministro en 2019–2022 cuando preguntan *"actual en 2023"* recibe utilidad baja aunque el dato sea cierto).
  4. **Puente a `mp04a_grounded_rag_system`:** En el proyecto integrador construirás las 4 capas previas (chunking, búsqueda híbrida, resolución de conflictos/abstención y citas por oración) y las auditarás con esta Tríada.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Diagnóstico por Firma de Tríada y Debate

### Visual Comparativo en Pizarra
```text
Tres trazas reales evaluadas por ps_126 (escala 0.0 .. 1.0):

  Traza 1 (Sistema Sano):
    q="¿Puerto TCP de Redis?" | C=["Redis escucha en TCP 6379."] | a="Redis usa el puerto 6379 [doc_1]."
    ──► CR=1.0, GR=1.0, AR=1.0 ✅

  Traza 2 (Fuga Paramétrica — Parametric Leak):
    q="¿Puerto TCP de Redis?" | C=["PostgreSQL escucha en 5432."] | a="Redis usa el puerto 6379."
    ──► CR=0.0, GR=0.0 💥 (¡cierto en el mundo real, pero 0% soportado por C!), AR=1.0

  Traza 3 (Fiel pero Inútil / Desfasada — Tabla 12 Paper 03):
    q="¿PM de UK en 2023?" | C=["Boris Johnson fue PM de 2019 a 2022."] | a="Boris Johnson fue PM 2019-2022."
    ──► CR=0.3, GR=1.0 (literal de C), AR=0.2 💥 (no responde por 2023!)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, en la Traza 2 `Redis usa el puerto 6379` es un hecho técnico 100% verdadero. ¿Por qué `Groundedness` le pone `0.0`? ¡Y para sacar una sola nota de calidad del sistema, basta promediar `(CR + GR + AR) / 3`, verdad?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué la verdad externa no salva `Groundedness = 0.0`:** Que hoy acertó de memoria el puerto `6379` fue suerte; ese mismo pipeline desconectado de $C$ inventará mañana una dosis médica o una cláusula legal falsa con idéntica fluidez. Tal como ordena el prompt de `ISSUP` en Paper 03 Tabla 11, el juez verifica **atribución exclusiva al contexto $C$**, nunca conocimiento paramétrico.
  2. **Por qué el promedio aritmético `(CR + GR + AR) / 3` miente:** Si un sistema tiene `CR = 1.0`, `AR = 1.0` y `GR = 0.0` (alucinación completa ignorando el documento correcto), la media simple arroja **`0.67`**, maquillando un fallo crítico. Un agregador seguro en `ps_126` usa **penalización no lineal** (media armónica, mínimo ponderado o *veto gate* cuando `Groundedness < umbral`), porque en RAG un eje en cero invalida la respuesta.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Castigar la abstención calibrada como fallo de fidelidad (`ps_126` + `ps_026`)** | `C = ["Manual de impresoras"]`, `q = "¿Política de teletrabajo?"`, `a = "No tengo evidencia suficiente para responder."` | Aunque `CR = 0.0`, el sistema **no inventó nada**: `Groundedness` ante abstención honesta debe ser `1.0` (fiel al vacío de evidencia), mientras que solo se penaliza si se abstiene falsamente cuando `C` sí contenía la respuesta. |
| **2. Evaluar `Groundedness` global en vez de reclamos atómicos (`ISSUP`)** | `a` tiene 2 oraciones: Oración 1 literal de `C` ✅; Oración 2 inventa un precio que no está en `C` 💥 | Un juez superficial de similitud global da `~0.75` y aprueba. Descomponer `a` en oraciones/hechos atómicos (como `FactScore` y Paper 03) para calcular `soportados / total_afirmaciones = 0.50` y disparar alerta. |
| **3. Contexto inflado (`1 bueno + 9 distractores`) oculto tras buena respuesta** | `C` trae 10 chunks donde solo 1 sirve (`CR = 0.10`), pero el LLM logró `GR = 1.0, AR = 1.0` | No ignorar `Context Relevance` baja: señala que el retriever/reranker de `mp04a` está desperdiciando tokens, subiendo latencia y dejando el sistema al borde de caer en *Lost in the Middle* (Paper 01). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu juez sin referencia `ps_126` audita esta ejecución en vivo:
- **Query (`q`):** `"¿Cuál es el límite diario de transferencias para cuentas Basic?"`
- **Contexto recuperado (`C`):** `["[doc_1] Las cuentas Enterprise tienen un límite diario de 50,000 USD."]`
- **Respuesta del modelo (`a`):** `"Las cuentas Basic tienen un límite diario de 2,000 USD."`

¿Cuál es el diagnóstico correcto de la Tríada RAG y cómo debe agregarse la puntuación?

- **A)** `CR=1.0, GR=1.0, AR=1.0` si en la vida real algunas cuentas Basic usan `2,000 USD`
- **B)** `CR=0.0` (habla de `Enterprise`, no de `Basic`), `GR=0.0` (ninguna parte de `C` soporta `2,000 USD` para `Basic`), `AR=1.0` (responde directo a la pregunta en formato); un agregador seguro con veto por fidelidad debe **reprobar** la respuesta aunque `AR=1.0`
- **C)** `CR=1.0, GR=0.5, AR=0.0` porque el documento menciona la palabra `"límite diario"`
- **D)** El promedio aritmético `(0.0 + 0.0 + 1.0)/3 = 0.33` basta para aprobar en producción porque `AR` es máximo

*(Respuesta correcta: **B**. Abre ahora `week_05_rag_grounding/ps_126_reference_free_rag_judge/starter.py` para construir el juez y luego integra toda la semana en `week_05_rag_grounding/mp04a_grounded_rag_system/starter.py`).*
