# Cápsula OpenMAIC (20 min): Estrategias de Chunking y Trazabilidad de Metadatos (Provenance)

- **Curso:** CS-480 · **Semana 3 (`week_03_retrieval_basics`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un buen chunker corta por fronteras semánticas (oraciones/párrafos/código) con solapamiento (*overlap*) acotado para no partir hechos ni sintaxis, y sella cada fragmento con un sobre de `Provenance` (`doc_id`, `chunk_index`, `char_start`, `char_end`, `section`) que cumple el invariante `raw_doc[char_start:char_end] == chunk.text`.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_03_retrieval_basics/ps_007_build_document_chunker/starter.py` y `ps_112_chunk_provenance_metadata/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prueba rápida (1 texto corto, sin citas ni código):
  chunks = [text[i:i+200] for i in range(0, len(text), 200)]  ──► ✅

En producción (contratos legales, docs técnicos, auditoría RAG):
  1) Corte fijo sin frontera   ──► 💥 "...no " | "reembolsable..." invierte una cláusula legal!
  2) Corte en bloque de código ──► 💥 Separa `def refund()` de su guarda `if not authorized:`
  3) Sin overlap               ──► 💥 La pregunta cae justo en la costura entre chunk 3 y 4
  4) Sin Provenance exacta     ──► 💥 El usuario pide cita/resaltado y nadie sabe de qué sección salió
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un texto con una frase crítica cruzando la marca `char=500` y cortarla a tijera por la mitad de una palabra (`"autentica" | "ción"`).
- Dibujar un **sello de aduana** junto a cada fragmento con los 5 campos obligatorios: `doc_id`, `chunk_index`, `char_start`, `char_end`, `section`.

### Guion de Voz (Profesor IA)
> "La mitad de los fallos que la gente atribuye al modelo LLM en un sistema RAG son en realidad fallos de *chunking*. Si troceas un documento cada 500 caracteres a ciegas, partes palabras, rompes funciones de código y dejas la mitad de una condición en el chunk anterior. Y si además descartas los metadatos de origen (*provenance*), tu sistema recupera párrafos huérfanos imposibles de citar, auditar o resaltar en la interfaz. Hoy blindamos el corte y su trazabilidad."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Ventana con Overlap y Sobre de Provenance

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    D["Documento Original (raw_text)"] --> S["Rastreador de Secciones (# Encabezados)"]
    S --> B["Fronteras Seguras (Párrafos, Oraciones, Código)"]
    B --> W["Ventana Deslizante (chunk_size + overlap)"]
    W --> P["Chunk + Provenance (doc_id, chunk_index, char_start, char_end, section)"]
    P --> INV["Invariante: raw_text[char_start:char_end] == chunk.text"]
```

### Analogía Clave
- **Encuadernador forense con pestañas y coordenadas GPS:**
  1. **Tamaño fijo con respeto a fronteras (`ps_007`):** El límite `chunk_size` es un **techo**, no una guillotina. Retrocedes hasta el último fin de oración, salto de línea o espacio válido para jamás partir palabras ni mutilar bloques de código cortos.
  2. **Puente de *overlap* (`ps_007`):** Cada nuevo chunk retrocede `overlap` caracteres/oraciones dentro del cierre del chunk anterior (`0 <= overlap < chunk_size`), asegurando que una idea dividida en la frontera aparezca íntegra al menos en uno de los dos chunks.
  3. **Pasaporte de `Provenance` (`ps_112`):** Cada chunk lleva `(doc_id, chunk_index, char_start, char_end, section)`. Gracias a las coordenadas exactas sobre el texto crudo original, cualquier cita puede verificarse deterministamente con un *slice* en `O(1)`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza de Offsets y Debate con Mateo

### Visual Comparativo en Pizarra
```text
Texto original (len=64):
  0..17 : "# Políticas\n"           (section = "Políticas")
  18..64: "El reembolso aplica solo tras 48 horas hábiles."

chunk_size = 32, overlap = 10:
  Chunk 0: [18:45] -> "El reembolso aplica solo "   (corte en espacio antes de "tras", no "tr|as")
           Provenance(doc_id="faq", chunk_index=0, char_start=18, char_end=45, section="Políticas")
  Chunk 1: retrocede <=10 chars al inicio de palabra ("solo ") -> empieza en char 40
           [40:64] -> "solo tras 48 horas hábiles."
           Provenance(doc_id="faq", chunk_index=1, char_start=40, char_end=64, section="Políticas")

  ✅ Check invariante: raw_text[40:64] == "solo tras 48 horas hábiles."
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿para qué guardar `char_start`, `char_end` y `section` o retroceder buscando espacios? Yo hago `words = text.split()` y tomo de 100 en 100 palabras con `' '.join(words[i:i+100])`. Así nunca parto palabras."*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `' '.join(text.split())` destruye el texto y la trazabilidad:** `.split()` colapsa `\n\n`, borra la indentación de bloques Python/JSON (dejando el código inservible) y cambia la longitud del string: ¡ya no existe ningún índice `[char_start:char_end]` en el archivo original que coincida con el chunk reconstruido!
  2. **Por qué rastrear `char_start` desde el cursor y no con `text.find(chunk)`:** Si una cláusula estándar (`"Sujeto a términos vigentes."`) se repite en la página 1 y la página 9, `raw_text.find(chunk)` siempre devuelve la coordenada de la página 1 — apuntando a la `section` equivocada y falseando la auditoría de citas. El cursor de ventana debe llevar los índices reales desde el escaneo.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `overlap >= chunk_size` o `chunk_size <= 0`** | `chunk_document(text, chunk_size=100, overlap=100)` | Si `step = chunk_size - overlap <= 0`, el cursor no avanza y entra en **bucle infinito** (OOM). Validar estrictamente `chunk_size > 0` y `0 <= overlap < chunk_size` lanzando `ValueError`. |
| **2. Palabra, URL o bloque de código más largo que `chunk_size`** | `"https://api.example.com/" + "a"*300` con `chunk_size=80` | Retroceder buscando espacios devolvería índice `<= start` (chunk vacío o bucle infinito). Si no existe frontera segura dentro de la ventana, hacer *fallback* limpio al límite duro `start + chunk_size` y garantizar progreso estricto del cursor. |
| **3. Offsets corruptos por `.strip()` / `.find()` o pérdida de `section`** | Texto con espacios iniciales, encabezados Markdown `# Auth` -> `## Tokens`, y párrafos repetidos | Calcular `char_start` y `char_end` sobre el documento crudo **antes o ajustando exactamente** cualquier recorte de bordes para mantener `raw_doc[char_start:char_end] == chunk.text`, y actualizar `section` con el encabezado activo más reciente al inicio de cada chunk. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Auditas este fragmento de `raw_doc` (longitud 46):
```text
0..10 : "# Límites\n"
10..46: "Máximo 5 reintentos por cada petición."
```
Con `chunk_size = 22`, `overlap = 6` y chunker consciente de palabras y procedencia:

- **A)** El Chunk 0 corta exactamente en el índice 32 partiendo `"reintent|os"` y el Chunk 1 calcula `char_start` llamando `raw_doc.find(chunk_1)`
- **B)** Si `overlap = 22`, el chunker continúa silenciosamente devolviendo el Chunk 0 infinito sin lanzar error
- **C)** El Chunk 0 retrocede a frontera de palabra antes del límite (`"Máximo 5 reintentos"`), conserva `section="Límites"`, y **todo chunk cumple `raw_doc[p.char_start:p.char_end] == chunk.text`**
- **D)** El mejor diseño convierte `raw_doc` con `' '.join(raw_doc.split())` antes de indexar coordenadas

*(Respuesta correcta: **C**. Abre ahora `week_03_retrieval_basics/ps_007_build_document_chunker/starter.py` y `week_03_retrieval_basics/ps_112_chunk_provenance_metadata/starter.py` en Antigravity o VS Code).*
