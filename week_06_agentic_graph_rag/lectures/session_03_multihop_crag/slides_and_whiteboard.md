# Cápsula 3 (20 min) — Razonamiento Multi-Hop a Escala de Repo y Corrective RAG (CRAG)

- **Semana:** 6 · `week_06_agentic_graph_rag`
- **Laboratorios:** `ps_077_multi_hop_two_doc_qa`, `ps_081_repo_scale_qa`, `ps_123_corrective_rag_crag`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: Preguntas Puente y Veneno del Retriever

```text
1) Pregunta Multi-Hop (ps_077):
   "¿Qué base de datos usa el proyecto dirigido por el ganador del premio Horizon 2024?"
   - Doc A: "Lucía Vega ganó el premio Horizon 2024."   ❌ NO menciona base de datos!
   - Doc B: "El proyecto Aurora de Lucía Vega corre sobre ClickHouse." ❌ NO menciona Horizon!
   ──► Búsqueda directa solo trae Doc A! Sin segundo salto hacia "Lucía Vega" -> 💥 Fallo!

2) Repo de 500 archivos (ps_081):
   Meter todo el repo en el prompt explota ventana y dinero (Lost in the Middle!).
   ──► Hace falta mapa estructural de símbolos/archivos + carga perezosa bajo demanda!

3) Corrective RAG (CRAG, ps_123):
   Retriever local devolvió 4 chunks obsoletos / fuera de tema (`Incorrect`).
   Si pasas basura al generador: Garbage In ──► 💥 Alucinación In-Context!
```

**Hoy aprendemos:** Encadenar saltos de evidencia (**Multi-Hop**), explorar repositorios enormes mediante **índice estructural antes de leer archivos completos**, y corregir recuperaciones fallidas con el **evaluador + refinador de tiras de CRAG**.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Tres Patrones de Recuperación Activa

```mermaid
flowchart LR
    Q["Consulta compleja"] --> C{"¿Retriever Evaluador CRAG?"}
    C -- "CORRECT" --> D1["Decompose-then-Recompose (filtrar tiras clave)"]
    C -- "AMBIGUOUS" --> D2["Tiras internas + Búsqueda Externa / Web"]
    C -- "INCORRECT" --> D3["Descartar índice local + Rewrite + Web Search"]
    Q --> MH["Hop 1 (entidad puente: Lucía Vega) -> Hop 2 (Aurora + ClickHouse)"]
    Q --> RP["Mapa del Repo (paths + símbolos) -> Abrir solo archivos necesarios"]
```

**Analogía de Sistemas:** Un detective no resuelve un caso leyendo el archivador entero ni confiando ciegamente en la primera carpeta que le pasa el becario:
- Si la carpeta trae una pista (*Lucía Vega*), abre una **segunda orden de búsqueda** con ese nombre (**Multi-Hop**, `ps_077`).
- En una biblioteca gigante, consulta primero el **catálogo de archivos y símbolos** antes de bajar libros completos a la mesa (**Repo-Scale**, `ps_081`).
- Si el becario trajo folletos irrelevantes (**CRAG `Incorrect`**, `ps_123`), **los tira a la basura** antes de escribir el informe y consulta una fuente externa fiable!

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza CRAG & Multi-Hop + Debate con Sofía

### Visual en Pizarra
```text
Evaluador CRAG (ps_123) con umbrales (upper=0.70, lower=0.30):
  Doc scores recibidos:
    - Caso 1 [0.82, 0.40, 0.15]: max >= 0.70 ──► VEREDICTO = CORRECT
        Acción: NO llama web; descompone en tiras (strips) y filtra las < umbral!
    - Caso 2 [0.55, 0.45]: ninguno >= 0.70 pero alguno >= 0.30 ──► VEREDICTO = AMBIGUOUS
        Acción: rescata tiras internas útiles + complementa con fallback/web search!
    - Caso 3 [0.22, 0.10]: todos < 0.30 ──► VEREDICTO = INCORRECT
        Acción: DESCARTA TODOS los locales + reescribe query + consulta fuente externa!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, en `CRAG` cuando el veredicto es `Correct` (`score=0.82`), ¿para qué perder tiempo descomponiendo el documento en tiras (*knowledge strips*) si ya sabemos que el documento es correcto? ¿Y en `ps_081` (repo QA), por qué no meter todos los archivos en chunks y hacer RAG vectorial común?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué CRAG refina incluso documentos `Correct` (*Decompose-then-Recompose*):** Un documento largo que sacó `0.85` puede tener 2 oraciones oro y 8 párrafos distractores sobre otra versión de API. Filtrar a **tiras atómicas relevantes** recorta tokens, protege contra *Lost in the Middle* (Paper 01) y sube la precisión factual.
  2. **Por qué RAG plano sufre en código a escala de repositorio (`ps_081`):** En código real, una función `charge_card()` en `billing/service.py` depende de tipos en `models/invoice.py` y constantes en `config/limits.py`. El RAG agéntico indexa un **mapa ligero (rutas, firmas y docstrings)** que cabe en contexto para que el agente navegue selectivamente (`locate -> read slice`) respetando un presupuesto estricto de bytes/tokens!

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Hop 2 idéntico a Hop 1 en Multi-Hop (`ps_077`)** | El agente extrae mal la pista puente y repite la misma búsqueda indefinidamente | Validar cambio de consulta/entidad puente en cada salto, deduplicar documentos acumulados y exigir evidencia de **ambos documentos** antes de concluir. |
| **2. Mezclar basura local al activar fallback `Incorrect` en CRAG (`ps_123`)** | Score `[0.15, 0.10]` -> un bug conserva esos chunks locales junto a la búsqueda web | En **`INCORRECT`**, los chunks locales quedan **100% purgados** antes de recomponer el contexto final; solo en `AMBIGUOUS` se combinan tiras internas filtradas + externas. |
| **3. Leer archivos enteros o rutas fuera del repo (`ps_081`)** | Un agente pide leer `../../../etc/passwd` o 3 archivos de `50,000` tokens que desbordan el presupuesto | Validar `path traversal` estrictamente dentro de `repo_root` y aplicar un **presupuesto duro de caracteres/tokens** (truncando con aviso de rango o leyendo solo slices relevantes). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu evaluador CRAG (`ps_123`) usa `upper_threshold = 0.70`, `lower_threshold = 0.30` y devuelve estas puntuaciones de relevancia para 3 documentos recuperados localmente:
`[0.25, 0.18, 0.12]`
Dentro de `d1` (`0.25`) hay además una frase obsoleta de 2021 que el generador podría copiar si se incluye.

¿Qué veredicto y secuencia de acciones debe ejecutar CRAG?

- **A)** Veredicto `AMBIGUOUS`: conserva las tiras de `d1` y las entrega directo sin buscar afuera
- **B)** Veredicto `CORRECT`: solo confía en `d1` porque fue el máximo del Top-3
- **C)** Veredicto **`INCORRECT`** (`max=0.25 < 0.30`): **descarta por completo los 3 documentos locales**, reescribe la consulta para búsqueda externa/alternativa y recompone solo las tiras externas relevantes
- **D)** Lanza `ValueError` porque ningún documento superó `0.70`

*(Respuesta correcta: **C**. Abre ahora `week_06_agentic_graph_rag/ps_077_multi_hop_two_doc_qa/starter.py`, `ps_081_repo_scale_qa/starter.py` y `ps_123_corrective_rag_crag/starter.py`).*
