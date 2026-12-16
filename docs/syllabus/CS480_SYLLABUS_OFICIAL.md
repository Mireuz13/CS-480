# CS-480: Ingeniería de Sistemas Agénticos y Producción

> **Propósito de este documento:** Syllabus oficial del curso, metodología didáctica adaptada para TDAH y especificación técnica para la generación de laboratorios de código (*Problem Sets*, *Machine Problems* y *Pruebas Quincenales*).

* **Formato:** Curso semestral de especialidad + punto de partida para principiantes (`Módulo 00`) + preparación intensiva + extensión de posgrado (`Módulos 0A–0C` + `Semanas 1–18`)
* **Carga total:** 38 ejercicios de nivelación (Python, Algoritmos y Stack) + 126 *Problem Sets* (`L01`–`L08`) + 12 *Machine Problems* (`MP1`–`MP11` · 294 funciones · ~31h) + 9 Pruebas Quincenales de Razonamiento + 3 semanas de Post-Entrenamiento y *Weight-Space Programming*
* **Enfoque pedagógico:** Cápsulas teóricas breves (máx. 20 min), *live coding* guiado en IDE, práctica inmediata en caliente y evaluaciones centradas en pensar y diagnosticar (no en memorizar).

---

## 1. Especificación para el Worker (Generación de Laboratorios y Pruebas)

Todo laboratorio, *Problem Set* o *Prueba Quincenal* generado a partir de este syllabus debe seguir este contrato técnico:

### 1.1. Entorno y Dependencias
* **Runtime:** Python `>=3.11` gestionado con `uv` (`pyproject.toml` en la raíz).
* **Dependencias base:** `pytest`, `pytest-asyncio`, `httpx`, `pydantic>=2.0`, `numpy`.
* **Dependencias por unidad:**
  * *Módulos 00, 0A y 0B:* Solo `stdlib` + `pytest` (cero dependencias externas para algoritmos y Python puro).
  * *Unidad I–II:* `transformers`, `torch`, `sentence-transformers` (opcional para embeddings locales).
  * *Unidad IV:* `openai-agents`, `langgraph`.
  * *Unidad VII:* `peft`, `trl`, `datasets`, `accelerate` (y `mergekit` / `vllm` en Semana 18).
* **Lenguajes auxiliares:** SQL/SQLite (`sqlite3` nativo), JSON/JSON Schema/JSON-RPC. TypeScript es opcional solo para UI/MCP en Node; Go/Rust no son requeridos.

### 1.2. Estructura de Directorios del Repositorio
```text
cs480-agentic-engineering/
├── pyproject.toml
├── README.md
├── exams/                     # 9 Pruebas quincenales (3 estaciones c/u)
│   ├── exam_01_python_dsa/
│   │   ├── station_1_bug_autopsy.md
│   │   ├── station_2_tradeoffs.md
│   │   └── station_3_code_surgery/
│   └── ...
├── week_00_python_from_zero/
├── week_00a_python_mastery/
├── week_00b_algorithms_dsa/
├── week_00c_stack_warmup/
├── week_01_model_apis/
│   ├── ps_01_parse_model_json/
│   │   ├── README.md          # Enunciado conciso (anti-muro de texto), firmas y ejemplos I/O
│   │   ├── starter.py         # Stubs con type hints y docstrings (sin solución)
│   │   ├── test_solution.py   # Suite pytest determinista
│   │   └── solution.py        # Implementación de referencia (opcional/oculta)
│   └── mp01_model_client/     # Machine Problem incremental
├── ...
└── week_18_weight_space/
```

### 1.3. Reglas de Diseño y Testing de Laboratorios
1. **Tests offline por defecto:** Todo ejercicio marcado sin `live` debe correr 100% offline con mocks/fixtures deterministas (`pytest`).
2. **Aislamiento de llamadas `live`:** Los ejercicios con etiqueta `live` deben marcar sus pruebas reales con `@pytest.mark.live` y proveer un cliente *mock* para validar la lógica sin gastar tokens.
3. **Problemas `debug`:** El archivo `starter.py` debe contener una implementación aparentemente funcional pero con el fallo silencioso ya inyectado, acompañada de un test que reproduce el bug.
4. **Problemas `optimize`:** Los tests deben verificar tanto exactitud funcional como métricas cuantitativas (tope de tokens, número de llamadas, complejidad temporal/espacial, *cache hit rate* o latencia simulada).
5. **Tipado estricto y enunciados cortos:** Todas las funciones públicas en `starter.py` deben incluir *type hints* completos. Los `README.md` deben ir al grano: objetivo en 2 líneas, diagrama/ejemplo I/O y comando `pytest` exacto.

---

## 2. Metodología Didáctica (Diseño Anti-TDAH)

### 2.1. Estructura de cada Clase: Formato 20 / 35 / 15
Cada sesión de estudio se divide en tres bloques estrictos para sostener la atención y maximizar la dopamina por *feedback* inmediato:

| Bloque | Duración | Entorno | Dinámica |
| :--- | :--- | :--- | :--- |
| **1. Cápsula Teórica** | **Máx. 20 min** (3 micro-bloques de 6 min) | Sala virtual (**OpenMAIC**: pizarra, slides y voz) | **1 sola idea central.** Min 0–2: *Qué se rompe en producción sin esto*. Min 2–12: *Modelo mental visual* con diagrama y analogía (cero muros de texto). Min 12–18: *Casos borde*. Min 18–20: pregunta relámpago antes de abrir el IDE. |
| **2. Live Coding Guiado** | **30–35 min** | **Antigravity / VS Code** en vivo | Se parte desde `starter.py` vacío (nunca código ya hecho). El profesor/agente narra cada decisión, **introduce un bug a propósito** para ver el test fallar en rojo y lo depura en vivo. Cada 10 min se corre `pytest` (rojo → verde). |
| **3. Micro-Práctica en Caliente** | **15–20 min** | Tu propio IDE | El bloque anterior deja 1 función incompleta o 1 test en rojo. Se resuelve de inmediato mientras el contexto está fresco, evitando la fricción de "empezar desde cero" después. |

### 2.2. Pruebas Quincenales (Cada 2 Semanas): "Para Pensar"
En lugar de exámenes largos de memoria, cada 2 semanas se realiza un **Sprint de Diagnóstico de 45 minutos** dividido en **3 estaciones de 15 minutos** con enunciados directos:

1. **Estación 1 — Autopsia de un Bug Silencioso (15 min):** Fragmento de 20–40 líneas que *corre sin lanzar excepciones* pero produce resultados erróneos. Tarea: identificar en qué línea ocurre el fallo y por qué.
2. **Estación 2 — Decisión de Arquitectura / Trade-offs (15 min):** Caso real acotado en 4 líneas con restricciones de latencia, costo o seguridad. Tarea: elegir entre 2–3 diseños y justificar en 3 *bullets* qué se gana y qué se sacrifica.
3. **Estación 3 — Cirugía de Código sin *Boilerplate* (15 min):** Entorno y tests listos; solo se escribe **una función crítica de 15–25 líneas**. Cero tiempo perdido en configuración.

#### Calendario de Evaluaciones Quincenales
| Prueba | Directorio | Al cierre de... | Foco de razonamiento |
| :--- | :--- | :--- | :--- |
| **Prueba 1** | `exam_01_python_dsa` | Módulos 0A + 0B | Fluidez en Python idiomático y elección de estructuras de datos / complejidad. |
| **Prueba 2** | `exam_02_apis_streaming` | Módulo 0C + Sem. 1 | Resiliencia de APIs, *streaming*, *retries* y validación estricta. |
| **Prueba 3** | `exam_03_context_retrieval` | Semanas 2 + 3 | Presupuesto de contexto, *prompt caching* y métricas de recuperación (BM25 + RRF). |
| **Prueba 4** | `exam_04_rag_grounding` | Semanas 4 + 5 | Diagnóstico de RAG roto, alucinaciones, citas y abstención (*no-answer*). |
| **Prueba 5** | `exam_05_agentic_rag_tools` | Semanas 6 + 7 | RAG agéntico, contratos JSON Schema e idempotencia en *tool calling*. |
| **Prueba 6** | `exam_06_loops_concurrency` | Semanas 8 + 9 | Concurrencia segura, control de bucles agénticos y límites de presupuesto. |
| **Prueba 7** | `exam_07_coding_multiagent` | Semanas 10 + 11 | Patrones de razonamiento, *Ralph loops*, edición de código y multi-agente. |
| **Prueba 8** | `exam_08_mcp_evals` | Semanas 12 + 13 | Protocolo MCP, *sandboxing*, diseño de *evals* y primera divergencia en trazas. |
| **Prueba 9** | `exam_09_prod_posttraining` | Semanas 14 a 18 | Seguridad (trifecta letal), arquitectura distribuida, LoRA/GRPO y *weight-space*. |

### 2.3. Ritual Semanal y Ponderación
* **Lunes a Jueves:** 1 sesión formato **20 / 35 / 15** o 2 problemas diarios (~45–60 min/día).
* **Viernes:** Problemas `debug` o `hard` de la semana (y **Prueba Quincenal** semana por medio).
* **Fin de semana:** *Machine Problem (MP)* o laboratorio de entrenamiento (2–4 horas).

| Componente | Peso | Criterio de aprobación |
| :--- | :--- | :--- |
| **Problem Sets (`implement`)** | 30% | Pasa 100% de la suite `pytest` con tipado limpio. |
| **Debug Labs (`debug`)** | 15% | Identifica y corrige fallos silenciosos sin romper casos base. |
| **Pruebas Quincenales (9 Sprints)** | 20% | Diagnóstico correcto, *trade-offs* sólidos y cirugía de código en verde. |
| **Benchmarks (`optimize`)** | 10% | Cumple cotas de llamadas, tokens, memoria o latencia. |
| **Capstone / Machine Problems** | 25% | Integración end-to-end en `MP1`–`MP11` y proyecto final. |

---

## Fase Preparatoria: Maestría en Python, Algoritmos y Stack (Antes de Agentes)

### Módulo 00: Python desde Cero (`week_00_python_from_zero`)
**Objetivo:** Llevar a quien nunca ha programado hasta el nivel que el Módulo 0A da por sabido (funciones, colecciones, errores, clases y archivos), usando únicamente `stdlib` y el mismo ciclo `starter.py` → `pytest` del resto del curso. Incluye la guía `GUIA_TERMINAL_E_INSTALACION.md` (terminal, `uv`, VS Code y primera prueba) y el mini-proyecto `mp00_rule_based_chatbot`.

#### 00.1. Primeros Pasos: Funciones, Variables y Texto
- [ ] `py0_01_first_program` — Tus primeras funciones: `return` vs `print`, texto con f-strings y el ciclo rojo → verde de `pytest`.
- [ ] `py0_02_variables_and_types` — Variables, operadores y tipos básicos (`int`, `float`, `str`, `bool`); convertir texto en números.
- [ ] `py0_03_strings` — Trabajar con texto: métodos, índices, cortes (*slices*), `split` y palíndromos.

#### 00.2. Decidir, Repetir y Empaquetar
- [ ] `py0_04_conditionals` — Tomar decisiones con `if / elif / else`, comparaciones y `and / or / not`.
- [ ] `py0_05_loops` — Repetir con `for`, `range` y `while`; el patrón del acumulador.
- [ ] `py0_06_functions` — Parámetros por defecto, devolver dos valores, reutilizar funciones y pasar funciones como valores.

#### 00.3. Colecciones
- [ ] `py0_07_lists` — Listas: filtrar, transformar, ordenar, comprensiones y la trampa del alias.
- [ ] `py0_08_dicts_and_sets` — Diccionarios y conjuntos; el patrón "contar cosas".

#### 00.4. Errores, Clases y Archivos
- [ ] `py0_09_reading_errors` — Leer *tracebacks* y salidas de `pytest` para cazar 4 bugs ya escritos (modo `debug`).
- [ ] `py0_10_exceptions` — Manejar errores con `try / except` y lanzar los propios con `raise`.
- [ ] `py0_11_classes_and_objects` — Clases, `__init__`, atributos y métodos (`Mensaje` y `Conversacion`).
- [ ] `py0_12_files_and_modules` — Leer y escribir archivos con `with open`, y usar `import` (`math`, `datetime`, `pathlib`).
- [ ] `mp00_rule_based_chatbot` — Mini-proyecto MP0: chatbot por palabras clave con historial, estadísticas y reglas cargadas desde archivo.

---

### Módulo 0A: Maestría en Python (`week_00a_python_mastery`)
**Objetivo del worker:** Generar 12 ejercicios de Python idiomático y avanzado usando únicamente `stdlib` para lograr fluidez completa antes de tocar APIs o frameworks.

#### 0A.1. Modelo de Datos, Tipado y Arquitectura Limpia
- [ ] `py_01_data_model_dunders` — Implementar una clase `TokenBuffer` con `__len__`, `__iter__`, `__getitem__`, `__repr__` y `__add__` para entender el protocolo de contenedores de Python.
- [ ] `py_02_protocols_and_generics` — Definir interfaces estructurales con `typing.Protocol`, `TypeVar` y `Generic` (ej. un `Repository[T]` y un `ModelClient` desacoplado).
- [ ] `py_03_dataclasses_and_slots` — Comparar `@dataclass(frozen=True, slots=True)` vs. clases normales en inmutabilidad, *hashing* (uso como claves de diccionario/caché) y consumo de memoria.
- [ ] `py_04_context_managers` — Implementar context managers síncronos (`__enter__`/`__exit__`, `@contextmanager`) y asíncronos (`__aenter__`/`__aexit__`) para medir latencia, controlar presupuestos y asegurar limpieza de recursos.

#### 0A.2. Funciones de Orden Superior, Iteradores y Generadores
- [ ] `py_05_decorators_with_state` — Escribir decoradores parametrizados preservando metadatos (`functools.wraps`): caché LRU con TTL, *logging* de argumentos y *rate limiter*.
- [ ] `py_06_generators_and_pipelines` — Construir un pipeline de procesamiento de texto en *streaming* encadenando generadores (`yield`, `yield from`, `itertools.islice`, `batched`) con memoria $O(1)$.
- [ ] `py_07_closures_and_partials` — Usar `functools.partial`, *closures* y `inspect.signature` para inspeccionar parámetros de funciones dinámicamente (base directa para generar *Tool Specs* en `L04`).

#### 0A.3. Concurrencia, Errores y Robustez
- [ ] `py_08_asyncio_primitives` — Dominar `asyncio.TaskGroup`, `asyncio.Semaphore` (control de concurrencia máxima), `asyncio.Queue` (productor-consumidor) y cancelación segura (`CancelledError`).
- [ ] `py_09_threads_vs_processes` — Distinguir tareas *I/O-bound* (`asyncio` / `ThreadPoolExecutor`) vs. *CPU-bound* (`ProcessPoolExecutor`) y entender el impacto del GIL.
- [ ] `py_10_exception_hierarchy` — Diseñar una jerarquía de excepciones personalizadas (`TransientError`, `PermanentError`, `BudgetExceededError`) con `ExceptionGroup` y encadenamiento (`raise ... from e`).
- [ ] `py_11_logging_and_observability` — Configurar `logging` estructurado en JSON con `contextvars.ContextVar` para propagar un `trace_id` automáticamente entre corrutinas.
- [ ] `py_12_file_io_and_pathlib` — Operaciones seguras con `pathlib.Path`: resolución de rutas relativas, prevención de *path traversal* (`resolve().is_relative_to()`) y escrituras atómicas con archivos temporales.

---

### Módulo 0B: Algoritmos y Estructuras de Datos para Programación y Agentes (`week_00b_algorithms_dsa`)
**Objetivo del worker:** Generar 12 ejercicios en `stdlib` que cubran tanto algoritmos fundamentales de programación como sus aplicaciones directas en búsqueda, planificación, memoria y control de agentes.

#### 0B.1. Estructuras Fundamentales, Búsqueda y Optimización Clásica
- [ ] `alg_01_hashmaps_and_lru_cache` — Implementar un **LRU Cache** $O(1)$ desde cero (tabla hash + lista doblemente enlazada) para entender memoización y caché semántico.
- [ ] `alg_02_sliding_window_and_two_pointers` — Ventana deslizante (*Sliding Window*) y dos punteros aplicados a *chunking* con solapamiento y control de presupuestos de tokens en flujos continuos.
- [ ] `alg_03_heaps_and_top_k` — Usar colas de prioridad (`heapq`) para mantener el **Top-K** de documentos más relevantes en un stream de $N$ elementos en $O(N \log K)$ sin ordenar todo.
- [ ] `alg_04_trie_and_inverted_index` — Construir un **Trie** (autocompletado/prefijos) y un **Índice Invertido** con intersección de *posting lists* (base de BM25 y búsqueda híbrida).

#### 0B.2. Grafos, Árboles y Planificación (Núcleo de Workflows y Agentes)
- [ ] `alg_05_bfs_dfs_and_cycle_detection` — Recorridos **BFS** (camino más corto) y **DFS** con detección de ciclos en grafos dirigidos (base para detectar bucles infinitos en agentes y grafos de estado).
- [ ] `alg_06_dag_topological_sort` — Ordenamiento topológico (algoritmo de Kahn) sobre un **DAG** para planificar y ejecutar subtareas dependientes en paralelo (*fan-out / fan-in*).
- [ ] `alg_07_dijkstra_and_astar` — Búsqueda de costo mínimo (**Dijkstra / A\***) aplicada a enrutamiento de modelos/herramientas bajo restricciones de costo y latencia.
- [ ] `alg_08_backtracking_and_beam_search` — **Backtracking** y **Beam Search** (exploración de los $k$ mejores caminos parciales) aplicados a planificación multi-paso y *Tree of Thoughts*.

#### 0B.3. Programación Dinámica, Diffing y Algoritmos de Sistemas
- [ ] `alg_09_dynamic_programming_knapsack` — **Programación Dinámica** (problema de la mochila 0/1) aplicado a *Context Packing*: elegir el subconjunto de documentos de mayor relevancia que quepa dentro de un presupuesto estricto de tokens.
- [ ] `alg_10_lcs_and_fuzzy_diff` — Subsecuencia Común Más Larga (**LCS** / distancia de Levenshtein) para aplicar parches de código tolerantes a pequeños cambios (*drift*) sin corromper archivos.
- [ ] `alg_11_token_bucket_rate_limiter` — Algoritmo **Token Bucket** y *Sliding Window Log* para limitar peticiones por minuto (RPM) y tokens por minuto (TPM) sin violar cuotas de API.
- [ ] `alg_12_mcts_bandits_basics` — Fundamentos de exploración vs. explotación (**Multi-Armed Bandits / UCB1** y esqueleto de **MCTS**) como puente conceptual hacia la toma de decisiones de agentes y *Reinforcement Learning* (Unidad VII).
- [ ] **Prueba Quincenal 1 (`exam_01_python_dsa`):** Sprint de 45 min (Python idiomático + estructuras de datos y complejidad).

---

### Módulo 0C: Stack Técnico del Curso (`week_00c_stack_warmup`)
**Objetivo del worker:** Generar 14 mini-ejercicios autocontenidos con `starter.py` + `test_solution.py` para dominar las librerías exactas del curso (Pydantic, `httpx`, `numpy`, `transformers`, SQLite, `pytest` y frameworks).

#### 0C.1. Pydantic, JSON Schema y Parsing Defensivo
- [ ] `w00_01_pydantic_typing` — Tipado con `TypedDict`/`dataclass` y validación estricta con Pydantic v2 (`BaseModel`, `Field`, `model_validate_json`).
- [ ] `w00_02_token_generator` — Generador con `yield` que emite palabras secuencialmente simulando *streaming* de tokens.
- [ ] `w00_03_async_timeouts` — Lanzar 5 tareas concurrentes con `asyncio.gather` y `asyncio.wait_for` con *timeout* individual sin bloquear el resto.
- [ ] `w00_04_retry_decorator` — Decorador `@retry` que captura excepciones específicas y reintenta 3 veces con *exponential backoff* (`1s`, `2s`, `4s`).
- [ ] `w00_05_dirty_json_parser` — Extraer y parsear JSON envuelto en bloques Markdown o texto extra usando `json.loads` y `re`.
- [ ] `w00_06_manual_json_schema` — Escribir a mano el JSON Schema de `buscar_orden(order_id: str, incluir_items: bool = False)` y compararlo contra `Pydantic.model_json_schema()`.

#### 0C.2. HTTP, APIs REST y Streaming (SSE)
- [ ] `w00_07_httpx_async_client` — Cliente `httpx.AsyncClient` con `Authorization: Bearer` y manejo diferenciado de `200`, `400`, `429` y `500`.
- [ ] `w00_08_sse_stream_reader` — Consumir un stream *Server-Sent Events* (`data: {...}`) con `httpx.stream()` acumulando el texto en tiempo real.
- [ ] `w00_09_raw_llm_http_call` — Petición `POST` cruda sin SDK a una API LLM para inspeccionar `usage`, `stop_reason` y `content` (`live`).

#### 0C.3. Álgebra Básica, SQL, Testing y Frameworks
- [ ] `w00_10_cosine_similarity_numpy` — Producto punto y similitud coseno vectorizada (`np.dot`, `np.linalg.norm`) entre 1 query y 100 documentos sin bucles `for`.
- [ ] `w00_11_hf_tokenizer_roundtrip` — Cargar `transformers.AutoTokenizer`, codificar texto/código a IDs y verificar el *round-trip* de decodificación.
- [ ] `w00_12_sqlite_chat_history` — Tabla `messages(session_id, role, content, created_at)` en `sqlite3`: inserción, consulta de últimos $N$ turnos y transacciones.
- [ ] `w00_13_pytest_mocking` — 3 tests unitarios con `pytest` + `monkeypatch`/`unittest.mock` simulando respuestas HTTP sin red.
- [ ] `w00_14_frameworks_hello_world` — Agente mínimo con 1 herramienta en OpenAI Agents SDK y LangGraph dentro de un entorno `uv` limpio (`live`).

---

## Unidad I: Fundamentos de LLMs y Contexto (`L01` · 21 problemas)

### Semana 1: Model APIs, Tokenización y Streaming (`week_01_model_apis`)
- [x] `#01` Get the JSON Out of a Model's Reply — `implement` | `stdlib` | `easy`
- [x] `#02` Validate LLM Structured Output — `implement` | `stdlib` | `easy`
- [ ] `#60` Make Your First Model Call — `implement` | `live` | `easy`
- [ ] `#64` Price a Call — `implement` | `stdlib` | `easy`
- [ ] `#12` Round-Trip Text Through a Tokenizer — `implement` | `transformers` | `easy`
- [ ] `#14` Format a Conversation With a Chat Template — `implement` | `transformers` | `medium`
- [ ] `#66` Sample the Next Token — `implement` | `stdlib` | `medium`
- [ ] `#03` Retry a Failed Model Call — `implement` | `stdlib` | `easy`
- [ ] `#38` Batch Calls Without Tripping the Rate Limit — `implement` | `agent` | `medium`
- [ ] `#65` Assemble a Reply From a Stream — `implement` | `stdlib` | `medium`
- [ ] `#36` Parse JSON From a Stream — `implement` | `stdlib` | `medium`
- [ ] **MP1 — Proyecto 08:** *Build a model client* (`27 pasos` · `~2h` · historial, continuación de respuestas truncadas, JSON validado, streaming, retries y cálculo de costo)
- [ ] **Prueba Quincenal 2 (`exam_02_apis_streaming`):** Sprint de 45 min (APIs resilientes, streaming, retries y validación).

### Semana 2: Context Engineering y Prompt Caching (`week_02_context_engineering`)
- [ ] `#61` Carry the Conversation Yourself — `debug` | `agent` | `easy`
- [ ] `#62` Ask Again When the JSON Is Wrong — `implement` | `agent` | `medium`
- [ ] `#63` Handle the Reply That Got Cut Off — `implement` | `agent` | `medium`
- [ ] `#39` Trim the Conversation, Keep the System Prompt — `implement` | `agent` | `medium`
- [ ] `#35` Stay Under the Token Budget — `optimize` | `agent` | `medium`
- [ ] `#69` Compact a Long Conversation Without Losing the Decision — `implement` | `live` | `medium`
- [ ] `#68` Pick the Examples That Fit the Question — `implement` | `live` | `medium`
- [ ] `#70` Put the Answer Where the Model Will Read It — `implement` | `live` | `medium`
- [ ] `#71` Lay Out the Prompt So the Cache Hits — `optimize` | `stdlib` | `medium`
- [ ] `#67` Fix the System Prompt That Leaks — `debug` | `live` | `medium`
- [ ] **MP2 — Proyecto 04:** *Make the prompt earn its tokens* (`20 pasos` · `~2h` · accuracy, tokens y reutilización de prompt cache)

---

## Unidad II: Búsqueda, Recuperación y RAG Avanzado (`L02` y `L03` · 33 problemas)

### Semana 3: Retrieval Clásico, Híbrido y Reranking (`week_03_retrieval_basics`)
- [ ] `#04` Calculate Embedding Similarity — `implement` | `numpy` | `easy`
- [ ] `#05` Build Top-K Semantic Search — `implement` | `numpy` | `easy`
- [ ] `#06` Generate Embeddings with Hugging Face — `implement` | `pytorch` | `medium`
- [ ] `#07` Build a Document Chunker — `implement` | `stdlib` | `easy`
- [ ] `#112` Tell Each Chunk Where It Came From — `implement` | `stdlib` | `medium`
- [ ] `#40` Build BM25 From Scratch — `implement` | `stdlib` | `medium`
- [ ] `#47` Fuse BM25 and Dense Search With RRF — `implement` | `stdlib` | `medium`
- [ ] `#24` Measure Retrieval with Recall@k and MRR — `implement` | `numpy` | `medium`
- [ ] **MP3 — Proyecto 03 (Parte 1):** *Search the problem catalog* (`22 pasos` · `~2h` · BM25 + índice denso + fusión híbrida)
- [ ] **Prueba Quincenal 3 (`exam_03_context_retrieval`):** Sprint de 45 min (presupuesto de contexto, prompt caching y BM25/RRF).

### Semana 4: Búsqueda Semántica Avanzada y Late Interaction (`week_04_advanced_retrieval`)
- [ ] `#72` Search by Meaning, Not by Words — `implement` | `live` | `medium`
- [ ] `#75` Rewrite the Query Before You Search — `implement` | `live` | `medium`
- [ ] `#76` Filter by Metadata Before You Rank — `implement` | `live` | `medium`
- [ ] `#37` Rerank the Retrieved Chunks — `implement` | `live` | `medium`
- [ ] `#73` Rerank With a Model That Understands the Question — `implement` | `live` | `medium`
- [ ] `#117` Search With the Answer You Hope to Find *(HyDE)* — `implement` | `stdlib` | `medium`
- [ ] `#122` Late Interaction: Score Every Token *(ColBERT)* — `implement` | `stdlib` | `medium`
- [ ] **MP3 — Proyecto 03 (Parte 2):** Cierre de reranking y benchmarking de `Recall@k` y `MRR`

### Semana 5: RAG Base, Grounding y Abstención (`week_05_rag_grounding`)
- [ ] `#08` Build Your First RAG Pipeline — `agent loop` | `agent` | `medium`
- [ ] `#53` Answer With Citations, or Say You Can't — `implement` | `live` | `medium`
- [ ] `#74` Check Every Sentence Has a Source — `implement` | `live` | `medium`
- [ ] `#26` Make the Model Admit It Doesn't Know — `implement` | `live` | `hard`
- [ ] `#80` Know When Not to Retrieve — `implement` | `live` | `medium`
- [ ] `#79` Decide When Two Documents Disagree — `implement` | `live` | `medium`
- [ ] `#09` Fix a Broken RAG System — `debug` | `pytorch` | `hard`
- [ ] `#126` Judge a RAG Answer Without an Answer Key — `implement` | `stdlib` | `medium`
- [ ] **MP4A — Proyecto 11:** *Build a RAG system* (`26 pasos` · `~3h` · chunking, búsqueda híbrida, citas, abstención y verificación por oración)
- [ ] **Prueba Quincenal 4 (`exam_04_rag_grounding`):** Sprint de 45 min (autopsia de RAG roto, alucinaciones, citas y abstención).

### Semana 6: RAG Agéntico, Estructural y Grafos (`week_06_agentic_graph_rag`)
- [ ] `#78` Hand Retrieval to the Model as a Tool — `implement` | `live` | `medium`
- [ ] `#118` Ask Four Ways, Fuse the Rankings — `implement` | `stdlib` | `medium`
- [ ] `#119` Check the Filter the Model Wrote — `implement` | `stdlib` | `medium`
- [ ] `#120` Search Small, Return Big — `implement` | `stdlib` | `medium`
- [ ] `#121` Cut Where the Meaning Changes — `implement` | `stdlib` | `medium`
- [ ] `#77` Answer the Question That Needs Two Documents — `implement` | `live` | `hard`
- [ ] `#81` Answer From a Repo That Does Not Fit — `implement` | `live` | `hard`
- [ ] `#123` Grade the Retrieval, Then Correct It *(CRAG)* — `implement` | `stdlib` | `medium`
- [ ] `#124` Build a RAPTOR Tree and Search It Collapsed — `implement` | `stdlib` | `medium`
- [ ] `#125` GraphRAG: Merge the Graph, Answer the Global Question — `implement` | `stdlib` | `medium`
- [ ] **MP4B — Proyecto 07:** *Build a RAG system on Jev* (`20 pasos` · `~2h` · RAG sin vectores mediante scoring de pasajes)

---

## Unidad III: Tool Calling y Contratos de Ejecución (`L04` · 13 problemas)

### Semana 7: Tool Specs, Validación y Routing (`week_07_tool_specs`)
- [ ] `#21` Dispatch a Model's Tool Call — `implement` | `agent` | `easy`
- [ ] `#101` Turn a Function Into a Tool Spec — `implement` | `stdlib` | `medium`
- [ ] `#22` Refuse the Arguments a Model Invented — `implement` | `agent` | `medium`
- [ ] `#25` Route a Question to the Right Tool — `implement` | `live` | `medium`
- [ ] `#102` Rewrite the Descriptions Until Requests Route Right — `debug` | `live` | `medium`
- [ ] `#103` Offer Only the Tools This Request Needs — `implement` | `live` | `medium`
- [ ] `#104` Return an Error the Model Can Fix — `debug` | `live` | `medium`
- [ ] **MP5 — Proyecto 05 (Parte 1):** *Build the tools for a support desk* (`28 pasos` · `~3h`)
- [ ] **Prueba Quincenal 5 (`exam_05_agentic_rag_tools`):** Sprint de 45 min (RAG agéntico, JSON Schema y diseño de herramientas).

### Semana 8: Concurrencia, Idempotencia y Workspace (`week_08_tool_execution`)
- [ ] `#54` Keep the File Tools Inside the Workspace — `implement` | `stdlib` | `easy`
- [ ] `#48` Run Tools In Parallel, With Timeouts — `implement` | `stdlib` | `medium`
- [ ] `#105` Make the Tool Safe to Call Twice — `debug` | `stdlib` | `medium`
- [ ] `#107` Catch the Tool Call the Model Already Made — `implement` | `stdlib` | `medium`
- [ ] `#116` Return a Search Reply That Fits the Context — `implement` | `stdlib` | `medium`
- [ ] `#109` Diff Two Directory Trees Into the Fewest Edits — `implement` | `stdlib` | `medium`
- [ ] **MP5 — Proyecto 05 (Parte 2):** Cierre e idempotencia de herramientas (ej. reembolso no duplicable)

---

## Unidad IV: Bucles Agénticos, Coding Agents y Multi-Agente (`L05` · 32 problemas)

### Semana 9: El Bucle Agéntico, Control y Frameworks (`week_09_agent_loop`)
- [ ] `#10` Build a Tool-Calling Agent Loop — `agent loop` | `agent` | `medium`
- [ ] `#113` Run a ReAct Loop on Plain Text — `implement` | `stdlib` | `medium`
- [ ] `#49` Stop the Loop Inside a Dollar Budget — `implement` | `live` | `medium`
- [ ] `#57` Ask Before You Delete — `agent loop` | `agent` | `medium`
- [ ] `#44` Remember What Matters — `implement` | `live` | `medium`
- [ ] `#11` Build an Agent with the OpenAI Agents SDK — `agent loop` | `live` | `medium`
- [ ] `#29` Build a LangGraph With a Conditional Edge — `implement` | `langgraph` | `medium`
- [ ] `#30` Fix a LangGraph That Forgets Everything — `debug` | `langgraph` | `hard`
- [ ] **MP6 — Proyecto 01:** *An agent from scratch, step by step* (`28 pasos` · `~3h`)
- [ ] **MP7 — Proyecto 02:** *Build a harness* (`12 pasos` · `~1h`)
- [ ] **Prueba Quincenal 6 (`exam_06_loops_concurrency`):** Sprint de 45 min (concurrencia, control de bucles y presupuesto).

### Semana 10: Patrones de Razonamiento, Ralph Loops y Coding (`week_10_coding_agents`)
- [ ] `#15` Ask Five Times, Keep the Majority — `implement` | `live` | `medium`
- [ ] `#115` Vote on the Answer, Not the Reasoning — `implement` | `stdlib` | `medium`
- [ ] `#94` Answer In One Call, Not Five — `optimize` | `stdlib` | `easy`
- [ ] `#31` Write a Ralph Loop From Scratch — `implement` | `live` | `medium`
- [ ] `#114` Work a Ralph Loop Through Its Plan File — `implement` | `stdlib` | `medium`
- [ ] `#106` Apply the Model's Edit Without Mangling the File — `implement` | `stdlib` | `medium`
- [ ] `#32` Repair: `word_count` says every sentence is one word — `repair session` | `stdlib` | `medium`
- [ ] `#33` Repair: totals are wrong for amounts over $999 — `repair session` | `stdlib` | `medium`
- [ ] `#34` Repair: article URLs are full of dashes — `repair session` | `stdlib` | `medium`
- [ ] `#82` Repair: Inverness is charged the mainland rate — `repair session` | `stdlib` | `hard`
- [ ] **MP9 — Proyecto 10:** *Build a pi-style coding agent* (`23 pasos` · `~3h` · alternativa local: extender `MP7` con compactación de contexto y sesiones en JSON/SQLite)

### Semana 11: Investigación Autónoma y Multi-Agente (`week_11_multi_agent`)
- [ ] `#83` Find: how long does a sign-in last in production? — `search session` | `stdlib` | `medium`
- [ ] `#86` Agent: what one customer paid in September — `your agent` | `stdlib` | `easy`
- [ ] `#87` Agent: which migration added the column — `your agent` | `stdlib` | `easy`
- [ ] `#84` Agent: find the first timeout after the deploy — `your agent` | `stdlib` | `medium`
- [ ] `#85` Agent: every ticket one customer opened, and who took them — `your agent` | `stdlib` | `medium`
- [ ] `#88` Agent: which deploy broke sign-in, if the logs can say — `your agent` | `stdlib` | `medium`
- [ ] `#42` Hand Off to a Specialist Agent — `implement` | `live` | `medium`
- [ ] `#90` Hand Off Only What the Next Agent Needs — `implement` | `stdlib` | `easy`
- [ ] `#50` Fan Out to Workers and Merge — `implement` | `live` | `medium`
- [ ] `#89` Fan Out to Subagents Within a Budget — `implement` | `stdlib` | `medium`
- [ ] `#91` Pick the Answer When One Subagent Is Wrong — `implement` | `stdlib` | `medium`
- [ ] `#92` Fix the Supervisor That Dies With One Subagent — `debug` | `stdlib` | `medium`
- [ ] `#93` Share a Scratchpad Between Agents Without Losing Writes — `implement` | `stdlib` | `medium`
- [ ] **MP8 — Proyecto 12:** *Build a research agent that writes a cited report* (`26 pasos` · `~3h`)
- [ ] **Prueba Quincenal 7 (`exam_07_coding_multiagent`):** Sprint de 45 min (Ralph loops, edición de código y coordinación multi-agente).

---

## Unidad V: Protocolos (MCP), Evals y Tracing (`L06` y `L07` · 14 problemas)

### Semana 12: MCP y Sandboxing de Herramientas (`week_12_mcp_sandboxing`)
- [ ] `#18` Answer an MCP Handshake — `implement` | `stdlib` | `easy`
- [ ] `#19` Serve a Tool Call over MCP — `implement` | `stdlib` | `medium`
- [ ] `#20` Never Reply to an MCP Notification — `debug` | `stdlib` | `medium`
- [ ] `#51` Discover and Call Tools as an MCP Client — `implement` | `live` | `medium`
- [ ] `#108` Vet the MCP Server Before You Trust Its Tools — `implement` | `stdlib` | `medium`
- [ ] `#55` Sandbox the Shell Tool — `implement` | `stdlib` | `medium`
- [ ] **Mini-Lab 12:** Servidor y cliente MCP local sobre `stdio` exponiendo una herramienta de shell *sandboxed* con lista blanca de comandos.

### Semana 13: Evaluación, Jueces LLM y Tracing (`week_13_evals_tracing`)
- [ ] `#27` Score a Model Against a Golden Set — `implement` | `live` | `medium`
- [ ] `#16` Score an Answer with an LLM Judge — `implement` | `live` | `medium`
- [ ] `#110` Swap the Answers Before You Trust the Judge — `implement` | `stdlib` | `medium`
- [ ] `#111` Measure the Judge Against People — `implement` | `stdlib` | `medium`
- [ ] `#41` Catch the Regression Between Two Versions — `implement` | `stdlib` | `medium`
- [ ] `#43` Write the Tests That Catch the Bug — `write tests` | `stdlib` | `medium`
- [ ] `#45` Find the First Turn That Went Wrong — `implement` | `agent` | `medium`
- [ ] `#46` Detect an Agent Stuck in a Loop — `agent loop` | `agent` | `medium`
- [ ] **MP10 — Proyecto 06:** *Build an eval harness* (`26 pasos` · `~3h` · golden set, scorers, juez LLM, puntaje de trazas y CI gate)
- [ ] **Prueba Quincenal 8 (`exam_08_mcp_evals`):** Sprint de 45 min (MCP, sandboxing, evals y primera divergencia en trazas).

---

## Unidad VI: Seguridad, Escala y Sistemas Distribuidos (`L08` · 14 problemas)

### Semana 14: Seguridad Agéntica y Costo/Latencia (`week_14_security_cost`)
- [ ] `#56` Redact Secrets Before They Reach the Model — `implement` | `stdlib` | `medium`
- [ ] `#17` Ignore the Instructions Hidden in Your Documents — `debug` | `live` | `hard`
- [ ] `#58` Gate the Tool That Sends Data Out — `agent loop` | `agent` | `hard`
- [ ] `#59` Fix the Agent That Follows the Web Page — `debug` | `live` | `hard`
- [ ] `#23` Stop Paying for the Same Answer Twice — `implement` | `live` | `medium`
- [ ] `#52` Try the Small Model First — `optimize` | `live` | `medium`
- [ ] `#28` Answer Over a Context That Does Not Fit — `implement` | `live` | `hard`
- [ ] `#13` Batch Generation Without Corrupting the Output — `debug` | `transformers` | `hard`
- [ ] **Mini-Lab 14:** Auditoría de seguridad (*trifecta letal*) y optimización de costo/latencia sobre el agente de `MP7`/`MP9`.

### Semana 15: Infraestructura Distribuida de Producción (`week_15_distributed_prod`)
- [ ] `#95` Run Agent Workers Off a Work Queue — `implement` | `stdlib` | `medium`
- [ ] `#96` Fix the Health Check That Kills Workers While They Warm Up — `debug` | `stdlib` | `medium`
- [ ] `#97` Fix the Autoscaler That Watches CPU — `debug` | `stdlib` | `medium`
- [ ] `#98` Fix the Worker That Drops Its Task on Shutdown — `debug` | `stdlib` | `medium`
- [ ] `#99` Elect One Leader With a Lease — `implement` | `stdlib` | `hard`
- [ ] `#100` Retry With Backoff Behind a Circuit Breaker — `implement` | `stdlib` | `hard`
- [ ] **Mini-Lab 15:** Servicio de workers resiliente con cola de trabajo, *graceful shutdown* y *circuit breaker*.

---

## Unidad VII: Post-Entrenamiento, LoRAs, RL y Weight-Space Programming (Posgrado)

### Semana 16: Fine-Tuning Eficiente — SFT, LoRA y QLoRA (`week_16_sft_lora`)
**Conceptos clave:** Cuándo hacer *fine-tuning* vs. RAG; destilación de trazas a datasets SFT; matemática de LoRA ($W' = W + \frac{\alpha}{r} B A$); QLoRA (NF4 + *paged optimizers*); *loss masking* y prevención de *catastrophic forgetting*.

**Laboratorios a generar:**
- [ ] `lab_16_01_lora_from_scratch` — Implementar una capa `LoRALinear` en PyTorch congelando $W$ y verificando gradientes únicamente en $A$ y $B$ (`pytest` sobre tensores sintéticos).
- [ ] `lab_16_02_trace_sft_dataset` — Script que convierte trazas exitosas de la Unidad IV en un dataset SFT con *chat templates* y *loss masking* (enmascarando con `-100` los tokens de `system`, `user` y `tool`).
- [ ] `lab_16_03_qlora_training` — Pipeline reproducible de entrenamiento QLoRA (`PEFT` + `TRL` o `Unsloth`) sobre un modelo 3B–8B, evaluado contra el modelo base usando `MP10`.

### Semana 17: Reinforcement Learning para Agentes — DPO, GRPO y RLVR (`week_17_rl_grpo`)
**Conceptos clave:** Optimización por preferencias (DPO), RL con Recompensas Verificables (RLVR), GRPO (*Group Relative Policy Optimization* sin crítico), diseño de funciones de recompensa deterministas y mitigación de *reward hacking*.

**Laboratorios a generar:**
- [ ] **MP11 — Proyecto 09:** *Multi-harness RL* (`28 pasos` · `~4h` · proxy de captura, grafo de *rollouts*, funciones de recompensa y construcción de *batches* para GRPO).
- [ ] `lab_17_01_grpo_verifiable_rewards` — Entrenar un modelo pequeño con `TRL` (`GRPOTrainer`) usando recompensas verificables (JSON válido + llamada correcta a herramientas) y registrar la curva recompensa vs. longitud de respuesta.

### Semana 18: Weight-Space Programming, Model Merging y Steering (`week_18_weight_space`)
**Conceptos clave:** *Task Vectors* y aritmética de pesos ($\theta_{\text{new}} = \theta_{\text{base}} + \lambda_1 \tau_{\text{code}} + \lambda_2 \tau_{\text{rag}}$); *Model Merging* (SLERP, TIES-Merging, DARE); serving Multi-LoRA (vLLM / LoRAX); *Activation Steering* / *Representation Engineering*.

**Laboratorios a generar:**
- [ ] `lab_18_01_task_vectors_merge` — Implementar aritmética de *Task Vectors* y fusión TIES/DARE en PyTorch (y/o `mergekit`) sobre dos adaptadores LoRA.
- [ ] `lab_18_02_activation_steering` — Extraer un vector de dirección en el espacio de activaciones (ej. abstención/concisión) e inyectarlo mediante un *forward hook* de PyTorch en tiempo de inferencia.
- [ ] **Honors Capstone:** Entrenar 2 adaptadores LoRA (uno en *tool-calling/coding* y otro en *RAG con citas*), fusionarlos en el espacio de pesos y comparar el modelo fusionado frente a un *router* Multi-LoRA en latencia, costo y puntaje de `MP10`.
- [ ] **Prueba Quincenal 9 (`exam_09_prod_posttraining`):** Sprint de 45 min (seguridad, sistemas distribuidos, LoRA/GRPO y *weight-space*).