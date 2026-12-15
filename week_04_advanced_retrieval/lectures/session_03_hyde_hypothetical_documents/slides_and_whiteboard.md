# Cápsula OpenMAIC (20 min): HyDE: Buscar con la Respuesta Hipotética en el Espacio Denso

- **Curso:** CS-480 · **Semana 4 (`week_04_advanced_retrieval`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Las preguntas cortas y las respuestas técnicas viven en vecindarios distintos del espacio vectorial (brecha pregunta-respuesta); **HyDE (Hypothetical Document Embeddings)** usa un LLM para redactar una respuesta hipotética en estilo documento, promedia su embedding (normalizado L2) con la query original para buscar en el índice real, y exige anclaje de la query para no caer en alucinación de entidades raras.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_04_advanced_retrieval/ps_117_hyde_hypothetical_doc_search/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo local (query usa las mismas palabras que el título del doc):
  Query: "configuración timeout HTTP"  ──► Doc: "Configuración de timeout HTTP" (cos=0.91 ✅)

En producción (preguntas cortas tipo diagnóstico vs. manuales técnicos largos):
  1) Asimetría Pregunta <-> Respuesta:
     Query: "¿Por qué mi contenedor muere con código 137?" (9 palabras, estilo duda)
     Doc:   "OOMKilled: el cgroup superó memory.limit_in_bytes y el kernel envió SIGKILL..."
     ──► 💥 Poca superposición de estilo/vocabulario: coseno bajo, queda en el puesto #35!

  2) El peligro real de HyDE sin anclaje (Entidades raras / privadas):
     Query: "¿Qué hace el flag interno `--x-nova-grace` en v3?"
     HyDE sin freno: LLM alucina "El flag --x-auth-timeout controla el cache Redis..."
     ──► 💥 El embedding hipotético arrastra la búsqueda hacia documentos de Redis falsos!
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un espacio vectorial 2D con dos islas separadas: **Nube de Preguntas (`"¿Por qué..."`, cortas)** vs. **Nube de Documentos Técnicos (`"Causa raíz: SIGKILL / OOM..."`, largos)**.
- Trazar una flecha punteada llamada **"Salto HyDE (`LLM -> Respuesta Hipotética`)"** que aterriza cerca del documento real, y dibujar una **ancla** de regreso hacia la query original para entidades raras.

### Guion de Voz (Profesor IA)
> "Incluso un buen Bi-Encoder sufre un problema geométrico fundamental: una pregunta de soporte tiene 8 palabras en tono interrogativo y casi nunca contiene los términos técnicos de la solución. En el espacio vectorial, esa pregunta vive lejos del párrafo declarativo que explica el arreglo. HyDE invierte la dirección de búsqueda: en vez de buscar con la pregunta, le pide al LLM un borrador de respuesta ideal —un 'documento hipotético'— y busca documentos *reales* parecidos a esa respuesta. Eso sí: cuando la pregunta incluye un código propietario o una entidad rara que el LLM desconoce, el borrador puede alucinar detalles falsos y desviar todo el vector si no lo promedias con la consulta original."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Geometría de HyDE y Flujo Paso a Paso

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    Q["Query Corta q"] --> EQ["emb(q) (Ancla)"]
    Q --> LLM["LLM Generador (Sin acceso al índice)"]
    LLM -->|"M borradores hipotéticos"| HD["Doc Hipotético h1..hM (Solo se usa para buscar)"]
    HD --> EH["emb(h1..hM)"]
    EQ --> AVG["Promedio Ponderado + L2 Norm"]
    EH --> AVG
    AVG -->|"Vector híbrido u_hyde"| IDX["Índice Real del Corpus"]
    IDX -->|"Top-K Docs Reales con Provenance"| OUT["Evidencia Verificada (h se descarta!)"]
```

### Analogía Clave y Ecuación Exacta
- **Boceto policial (*identikit*) para encontrar a la persona real en el archivo:**
  1. **El boceto no es la foto real:** Un testigo describe al sospechoso; el dibujante traza un retrato hablado (*documento hipotético*) para compararlo con fotografías reales del archivo policial (*índice vectorial*). Jamás metes el dibujo al juicio como prueba: **solo sirve para localizar la foto real**.
  2. **De pregunta a estilo-documento:** El LLM traduce la intención interrogativa (`"¿cómo evitar duplicados al reintentar pagos?"`) al dialecto declarativo del corpus (`"Llave de idempotencia HTTP, cabeceras Idempotency-Key y ventana de deduplicación..."`).
  3. **Centroide Normalizado L2 (`ps_117`):** Si generas $M$ documentos hipotéticos $\{h_1, \dots, h_M\}$ y combinas con el vector de la query original $e(q)$ con peso $\alpha \in [0, 1]$:
     $$\mathbf{v} = \alpha \cdot \hat{e}(q) + (1 - \alpha) \cdot \frac{1}{M} \sum_{m=1}^{M} \hat{e}(h_m), \qquad \mathbf{u}_{\text{hyde}} = \frac{\mathbf{v}}{\|\mathbf{v}\|_2}$$
     La división por $\|\mathbf{v}\|_2$ es obligatoria para que el producto punto siga midiendo similitud coseno exacta.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Geometría, Alucinación de Entidades Raras y Debate con Sofía

### Visual Comparativo en Pizarra
```text
1) Caso Exitoso (Concepto general — "contenedor muere 137"):
   emb(q)              = [0.80, 0.60]   (cos con Doc Real = 0.65)
   emb(doc_hipotetico) = [0.20, 0.98]   ("OOMKilled SIGKILL cgroup...")
   Doc Real en índice  = [0.10, 0.99]
   Promedio L2 (alpha=0.3): u_hyde = norm([0.38, 0.87]) = [0.40, 0.92]
   ──► cos(u_hyde, Doc Real) = 0.95  ✅ ¡Subió del #35 al #1!

2) Caso Peligroso (Entidad rara — "¿Qué es ERR_KRONOS_719?"):
   LLM no conoce ERR_KRONOS_719 -> alucina: "Error de certificado SSL en proxy Nginx..."
   emb(doc_hipotetico) apunta hacia Nginx/SSL (cos=0.15 con el doc real de Kronos!)
   Sin ancla (alpha=0.0) ──► 💥 Cero match con ERR_KRONOS_719!
   Con ancla (alpha=0.5) + rama léxica BM25 ──► ✅ Preserva entidad rara y no colapsa!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si el LLM ya redactó un documento hipotético que responde la pregunta, ¿por qué pierdo tiempo y dinero buscando en el índice vectorial en vez de entregarle al usuario esa respuesta directo? Y por otro lado, si el LLM alucina cosas, ¿HyDE no destruye la precisión siempre?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué el documento hipotético NO se entrega jamás al usuario:** El LLM puede inventar fechas, versiones de API, límites legales o parámetros falsos porque está generando *a ciegas* sin leer tus documentos privados. Lo que sí acierta notablemente bien es la **estructura semántica y el vocabulario técnico del área** (`OOMKilled`, `cgroup`, `SIGKILL`). Eso basta para aterrizar en la vecindad correcta del índice real, donde recuperas la fuente auditable con cifras verdaderas.
  2. **Cuándo HyDE brilla vs. cuándo falla (Entidades Raras):** HyDE brilla en consultas conceptuales, paráfrasis y búsqueda *zero-shot* donde el usuario no conoce la jerga técnica. Falla cuando la consulta depende de **entidades raras, códigos internos o hechos ultra-específicos** fuera del preentrenamiento del LLM, porque la alucinación desvía el vector. Por eso promediamos `emb(q)` con `emb(h)` y mantenemos señales léxicas/híbridas para términos exactos.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Alucinación de entidades raras o códigos internos** | Query: `"Timeout en servicio internal_rpc_v4b"` y el LLM genera texto sobre `"gRPC estándar v1"` | No usar HyDE puro (`alpha=0`) a ciegas: **promediar con el embedding de la query original** (`alpha > 0`) y/o combinar con búsqueda léxica para no perder la entidad rara. |
| **2. Olvidar re-normalizar L2 tras promediar (o hipotético vacío)** | Promedias `0.5 * e(q) + 0.5 * e(h)` (norma `< 1.0`, ej. `0.72`) o el generador devuelve `""` (`norm == 0`) | Re-normalizar siempre `v / ||v||_2` después de promediar; si el documento hipotético está vacío o tiene norma cero, hacer *fallback* limpio al embedding normalizado de la query original `e(q)`. |
| **3. Fuga del texto hipotético al contexto final RAG** | Un bug mete `[hypothetical_doc] + real_top_k` en la lista devuelta al generador de respuestas | **Prohibido:** el documento hipotético es un artefacto efímero de búsqueda y **jamás** debe devolverse como chunk recuperado ni citarse como fuente. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Implementas `hyde_search` en `ps_117` con vectores 2D normalizados L2:
- `emb(query)` = `[1.0, 0.0]` (query corta con entidad rara `"ERR_ZETA_9"`)
- `emb(hypothetical_doc)` = `[0.0, 1.0]` (el LLM alucinó un documento ortogonal a la query!)
- En tu índice real hay dos documentos normalizados: `doc_real = [0.8, 0.6]` y `doc_alucinado = [0.0, 1.0]`.

Si promedias `v = 0.5 * emb(query) + 0.5 * emb(hypothetical_doc)` y normalizas L2 para puntuar por producto punto:

- **A)** `u_hyde = [0.5, 0.5]` (sin re-normalizar) y `doc_alucinado` gana con score `0.5` sobre `doc_real` (`0.7`)
- **B)** `u_hyde = [0.707, 0.707]` tras re-normalizar L2; `cos(u_hyde, doc_real) ≈ 0.990 > cos(u_hyde, doc_alucinado) ≈ 0.707`, y el borrador hipotético **no** se incluye en los resultados
- **C)** El pipeline debe devolver el texto generado por el LLM como resultado `#1` porque tuvo el score más alto
- **D)** El promedio de dos vectores unitarios ortogonales siempre conserva norma `1.0`, así que normalizar L2 es redundante

*(Respuesta correcta: **B**. Nota cómo `0.5*(0.8) + 0.5*(0.6) = 0.70` sin normalizar, pero normalizado da `(0.707*0.8 + 0.707*0.6) ≈ 0.990`, y el ancla en la query salva a `doc_real` frente a la alucinación ortogonal! Abre ahora `week_04_advanced_retrieval/ps_117_hyde_hypothetical_doc_search/starter.py` en Antigravity o VS Code).*
