# Cápsula OpenMAIC (20 min): Pipeline RAG con Citas Verificables por Oración

- **Curso:** CS-480 · **Semana 5 (`week_05_rag_grounding`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un pipeline RAG de producción desacopla la recuperación no paramétrica (Paper 02: Lewis et al., 2020) de la generación paramétrica, pero esa unión solo es confiable si cada reclamo factual emite una cita explícita `[doc_id]` válida y supera una verificación determinista y semántica oración por oración sin citas inventadas.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_05_rag_grounding/ps_008_build_first_rag_pipeline/starter.py`, `ps_053_answer_with_citations_or_abstain/starter.py` y `ps_074_verify_sentence_citations/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo local (1 pregunta feliz, 2 documentos limpios):
  Retriever -> Prompt("Usa [doc_id]") -> LLM: "El plan cuesta 29 USD [doc_1]." ✅

En producción (10,000 consultas reales):
  1) Cita fantasma (ID alucinado) ──► 💥 "El reembolso es de 90 días [doc_7]." (¡solo recuperaste doc_1..3!)
  2) Contrabando sin cita         ──► 💥 Oración 1 cita [doc_1] ✅; Oración 2 inventa un dato de memoria 💥
  3) Cita cosmética (mismatch)    ──► 💥 Cita [doc_2] (ID real!), pero [doc_2] habla de horarios, no precios
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar el flujo `Query -> Retriever (D_k) -> Generador -> Respuesta` y colocar una **barrera roja** antes de entregar al usuario: **"Aduana Oración-por-Oración (`ps_074`)"**.
- Tachar `"Tiene [doc_1] al final -> Aprobado"` y escribir encima: **`1) doc_id ∈ Top-K` + `2) Entailment por oración`**.

### Guion de Voz (Profesor IA)
> "El paper fundador de RAG (Lewis et al., 2020) demostró que combinar una memoria no paramétrica con un generador reduce alucinaciones y supera a modelos cerrados en tareas intensivas en conocimiento. Pero en producción, el usuario no confía en prosa fluida sin trazabilidad. Si dejas que el LLM responda libremente o ponga una sola cita decorativa al final, cometerá tres fraudes silenciosos: inventar `[doc_id]` inexistentes, colar oraciones desde sus pesos paramétricos sin respaldo y citar documentos reales que dicen otra cosa. Hoy blindamos el pipeline de extremo a extremo."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Pipeline RAG (Paper 02) y Citas por Segmento

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    Q["Query x"] --> RET["Retriever p_eta (DPR / Hibrido Top-K)"]
    RET -->|"Pasajes + doc_id"| GEN["Generador p_theta (Citas por segmento)"]
    GEN -->|"Borrador con [doc_id]"| SEG["Segmentador de Oraciones"]
    SEG --> CHK1["1. Whitelist: doc_id in Top-K?"]
    CHK1 --> CHK2["2. Entailment: pasaje soporta oracion?"]
    CHK2 -->|"Pasa todas"| OK["Respuesta Verificada + Citas"]
    CHK2 -->|"Falla alguna"| ABS["Podar / Regenerar / Abstenerse (ps_053)"]
```

### Analogía Clave y Fundamento del Paper 02 (Lewis et al., 2020)
- **Periodista con expediente sellado y editor forense:**
  1. **Memoria dual del Paper 02 (`ps_008`):** El retriever $p_\eta(z \mid x) \propto \exp(d(z)^\top q(x))$ recupera el Top-$K$ de la memoria no paramétrica (índice de texto editable y legible), y el generador $p_\theta$ condiciona en $(x, z)$ para redactar la salida. En **RAG-Sequence**, un único documento $z$ genera toda la secuencia; en **RAG-Token**, cada token $y_i$ puede atender a un $z$ distinto (como combinar `Doc 2` para *The Sun Also Rises* y `Doc 1` para *A Farewell to Arms* en el ejemplo Hemingway, Fig. 2).
  2. **La brecha del RAG clásico:** En Paper 02, $z$ es una **variable latente** marginalizada e invisible al usuario, y el generador aún puede filtrar memoria paramétrica (`11.8%` de respuestas en Natural Questions sin estar en los pasajes; y en Paper 03 §C.1, `Llama2-chat`/`Alpaca` sacan `15%–20%` de aciertos fuera de los documentos).
  3. **Contrato de citas explícitas (`ps_053` + `ps_074`):** Obligamos al generador a etiquetar cada segmento factual con `[doc_id]` del Top-$K$ recuperado, y exigimos un verificador posterior que valide existencia de IDs y soporte oración por oración antes de responder o abstenerse.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Verificación Oración-por-Oración y Debate

### Visual Comparativo en Pizarra
```text
Contexto recuperado (retrieved_ids = {"doc_1", "doc_2"}):
  [doc_1]: "El Plan Pro cuesta 29 USD al mes."
  [doc_2]: "El soporte responde en menos de 4 horas."

Respuesta candidata (3 oraciones):
  S1: "El Plan Pro cuesta 29 USD mensuales [doc_1]."
      └─ ID {doc_1} ⊆ {"doc_1", "doc_2"} ✅ | Entailment vs doc_1: SUPPORTED ✅
  S2: "El soporte responde en menos de 4 horas y atiende 24/7 [doc_2]."
      └─ ID {doc_2} ⊆ {"doc_1", "doc_2"} ✅ | "atiende 24/7" NO está en doc_2 💥 (UNSUPPORTED!)
  S3: "Puedes cancelar sin penalización en cualquier momento [doc_9]."
      └─ ID {doc_9} ∉ {"doc_1", "doc_2"} 💥 (CITA INVENTADA!)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué dividir la respuesta en oraciones y revisar cada una? Si compruebo con un regex que al final del párrafo haya al menos un `[doc_1]` válido del Top-$K$, ¿no queda cubierta toda la respuesta y nos ahorramos complejidad?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Una cita al final no inmuniza al párrafo:** Si aceptas un único `[doc_1]` global, el modelo puede escribir `S1` verdadera con `[doc_1]` y luego pegar `S2` inventada desde sus pesos sin evidencia. La verificación granular (`ps_074`) segmenta por oración y exige que **todo reclamo factual** cargue su respaldo específico.
  2. **ID válido no significa soporte real (*Plausible but not supported*, Paper 03 Tabla 6):** En la auditoría humana de Paper 03, un modelo citó `Reference [1]` (que sí existía en su Top-$K$ y hablaba del ensayo *Lying* de Sam Harris) para afirmar que Sam Harris escribió *The Lie*. Un simple regex de `[doc_id] in retrieved_ids` aprobaría esa mentira; hace falta comprobar **soporte semántico (entailment)** entre la oración y sus pasajes citados.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Citas fantasma o formatos agrupados (`[doc_1, doc_2]`, `[0]`)** | Contexto `["doc_1", "doc_2"]`, pero el modelo emite `[doc_9]` o mezcla `[doc_1, doc_99]` | Normalizar extractores para citas individuales (`[doc_1]`), contiguas (`[doc_1][doc_2]`) o en lista (`[doc_1, doc_2]`), y exigir que **todos** los IDs citados pertenezcan al conjunto recuperado (nunca solo el primero). |
| **2. Oraciones partidas en abreviaturas o frases no factuales (`ps_074`)** | `"Según la v1.2 de la API (ej. GET /users), el límite es 60 req/min [doc_1]."` o `"No hay datos suficientes."` | Usar un segmentador que proteja decimales, versiones (`v1.2`), abreviaturas (`ej.`, `Dr.`) y URLs para no crear un fragmento huérfano sin cita; además, distinguir mensajes de **abstención/transición** de reclamos factuales que sí exigen cita. |
| **3. Oración multi-hecho respaldada por varios documentos (`[doc_1][doc_2]`)** | `"El Plan Pro cuesta 29 USD [doc_1] con soporte en 4h [doc_2]."` (como fusión *RAG-Token*) | Verificar el entailment de la oración contra el **conjunto unido** de sus pasajes citados (`doc_1 + doc_2`). Si evalúas cada documento por separado, ambos fallarán parcialmente y rechazarás una síntesis válida. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu pipeline `ps_008` recuperó únicamente `retrieved = {"doc_a": "La API v2.1 usa tokens JWT.", "doc_b": "Los tokens expiran en 15 minutos."}`.
El generador devuelve esta respuesta de 2 oraciones:
```text
Oración 1: "La API v2.1 utiliza tokens JWT que expiran en 15 minutos [doc_a][doc_b]."
Oración 2: "Para renovar el token debes llamar a /refresh [doc_c]."
```
¿Qué debe dictaminar el verificador oración-por-oración (`ps_074`) antes de emitir en `ps_053`?

- **A)** Aprobar ambas oraciones porque el texto incluye `[doc_a]`, que sí pertenece a `retrieved`
- **B)** Rechazar la Oración 1 porque `doc_a` por sí solo no menciona `"15 minutos"`, y aprobar la Oración 2
- **C)** Aprobar la Oración 1 (ambos IDs están en `retrieved` y `doc_a + doc_b` la soportan en conjunto) y rechazar la Oración 2 por cita fantasma `[doc_c]` sin soporte en el contexto
- **D)** Rechazar ambas porque `v2.1` divide la Oración 1 en dos fragmentos sin cita en `"La API v2"`

*(Respuesta correcta: **C**. Abre ahora `week_05_rag_grounding/ps_008_build_first_rag_pipeline/starter.py`, `ps_053_answer_with_citations_or_abstain/starter.py` y `ps_074_verify_sentence_citations/starter.py` en Antigravity o VS Code).*
