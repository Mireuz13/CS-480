# Runbook Maestro de Generación para Gemini 4 Hydrogen (Max Thinking)

> **Propósito:** Plan de ejecución por lotes (*batches*) para que **Gemini 4 Hydrogen en modo Max Thinking** genere el 100% de los ejercicios (`starter.py`, `solution.py`, `test_solution.py`, `README.md`), los 18 *Machine Problems / Mini-Labs* y las 9 *Pruebas Quincenales* sin degradación de contexto ni código superficial.

---

## 1. Por Qué Generar por Lotes (y No los 197 Ítems en un Solo Turno)

El curso consta de:
- **77 cápsulas teóricas de 20 minutos para OpenMAIC** (`<semana>/lectures/session_XX_.../`)
- **170 ejercicios individuales** (38 de nivelación + 126 *Problem Sets* + 6 laboratorios de post-entrenamiento)
- **18 proyectos integradores** (14 carpetas de *Machine Problems* `MP1`–`MP11`, 3 *Mini-Labs* y 1 *Honors Capstone*)
- **9 Pruebas Quincenales** (27 estaciones en total)

Cada ejercicio completo con calidad universitaria real (`README.md` pedagógico + `starter.py` + `solution.py` + `test_solution.py` con 6–12 tests verificados con `pytest`) ocupa **220–350 líneas de código limpio**. Generar todo en un único turno agotaría cualquier ventana de salida. Dividirlo en **12 olas coherentes** (o paralelizarlo con `/swarm` / `run_workflow` usando Gemini 4 Hydrogen en Max Thinking) garantiza que **cada test sea ejecutado y verificado en verde antes de pasar al siguiente lote**.

---

## 2. Estándar Canónico Obligatorio (Referencia Viva)

Todo ejercicio y cápsula OpenMAIC generados DEBEN replicar la arquitectura canónica ya implementada y verificada en:
- **Cápsula OpenMAIC de 20 min:** `week_01_model_apis/lectures/session_01_structured_json_extraction/` (`slides_and_whiteboard.md`, `openmaic_prompt.md`, `lightning_quiz.json`)
- **Laboratorio de código:**
  - `week_01_model_apis/ps_001_parse_model_json/README.md`
  - `week_01_model_apis/ps_001_parse_model_json/starter.py`
  - `week_01_model_apis/ps_001_parse_model_json/solution.py`
  - `week_01_model_apis/ps_001_parse_model_json/test_solution.py`

### Reglas Inquebrantables de Ingeniería para Hydrogen
1. **Selector Dinámico `starter.py` vs `solution.py` en `test_solution.py`:**
   Cada `test_solution.py` debe cargar `solution.py` cuando `CS480_TEST_SOLUTION=1` y `starter.py` por defecto:
   ```python
   def _load_target_module() -> ModuleType:
       here = Path(__file__).resolve().parent
       target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
       spec = importlib.util.spec_from_file_location(f"{here.name}_{target_file[:-3]}", here / target_file)
       assert spec is not None and spec.loader is not None
       module = importlib.util.module_from_spec(spec)
       spec.loader.exec_module(module)
       return module
   ```
2. **Offline-First 100% Determinista:**
   - `CS480_TEST_SOLUTION=1 uv run pytest <dir> -v -m "not live"` **DEBE pasar 100% en verde** sin red ni API keys.
   - En ejercicios `live`, se inyecta una interfaz/protocolo `ModelTransport` o `httpx.MockTransport` para probar toda la lógica (reintentos, parsing, presupuestos, *tool routing*) de forma determinista offline, y se agrega al menos 1 test `@pytest.mark.live` que hace `pytest.skip(...)` si no existe la API key en variables de entorno.
3. **Comportamiento Esperado de `starter.py` según el Modo:**
   - `implement` / `agent loop` / `your agent` / `search session`: Firmas con *type hints* completos, estructuras/dataclasses auxiliares definidas, docstrings precisos y `raise NotImplementedError(...)`.
   - `debug` / `repair session`: Código completo y realista con **1 o 2 bugs silenciosos de producción inyectados** (ej. mutación de estado compartido entre turnos, *off-by-one* en ventana de tokens, *padding* izquierdo vs. derecho en generación por lotes, respuesta a notificaciones JSON-RPC en MCP, fuga de prompt). `uv run pytest <dir>` sobre `starter.py` debe fallar en los tests que exponen el bug silencioso (y pasar los tests triviales).
   - `optimize`: Implementación base funcional pero subóptima en `starter.py` (ej. sin caché, $O(N^2)$, prompt con prefijo dinámico que rompe el *KV-cache*, o exceso de llamadas al LLM). `test_solution.py` mide y exige las cotas cuantitativas (`@pytest.mark.optimize`).
   - `write tests` (`ps_043`): Provee la función objetivo + un conjunto de implementaciones mutantes con bugs sutiles; `test_solution.py` verifica que la suite escrita por el estudiante en `starter.py` acepte la implementación sana y rechace todos los mutantes.
4. **Conexión Explícita con los 9 Papers (`readings/`):**
   En las semanas con lectura asignada (ver `readings/README.md`), el `README.md` del ejercicio y sus casos de prueba deben reflejar explícitamente los hallazgos del paper (ej. curva en `U` de *Lost in the Middle* en `ps_070`, *position bias swap* de *LLM-as-a-Judge* en `ps_110`, reflexión de *Self-RAG* en `ps_080`/`ps_123`, bucle `Thought/Action/Observation` de *ReAct* en `ps_113`, memoria jerárquica de *MemGPT* en `ps_044`, cascada de confianza de *FrugalGPT* en `ps_052`, defensa contra *Indirect Prompt Injection* en `ps_017`/`ps_059`).

---

## 3. Plan de Ejecución en 12 Olas (Lotes para Gemini 4 Hydrogen — Max Thinking)

Puedes ejecutar cada ola abriendo una sesión con **Gemini 4 Hydrogen (Max Thinking)** en este repositorio (o lanzando un `/swarm` donde cada worker Hydrogen tome una ola):

| Ola | Alcance de Carpetas | Ítems | Dependencias (`uv sync`) | Lecturas a Integrar |
| :-: | :--- | :-: | :--- | :--- |
| **Ola 1** | `week_00a_python_mastery` (`py_01`–`py_12`) | 12 | Base (`stdlib` + `pytest`) | — |
| **Ola 2** | `week_00b_algorithms_dsa` (`alg_01`–`alg_12`) + `exams/exam_01_python_dsa` | 12 + Exam 1 | Base (`stdlib` + `pytest`) | — |
| **Ola 3** | `week_00c_stack_warmup` (`w00_01`–`w00_14`) | 14 | Base + `--extra retrieval` | — |
| **Ola 4** | `week_01_model_apis` (restantes 10 PS + `mp01`) + `exams/exam_02_apis_streaming` | 10 + MP1 + Exam 2 | Base + `--extra retrieval` | — |
| **Ola 5** | `week_02_context_engineering` (10 PS + `mp02`) + `week_03_retrieval_basics` (8 PS + `mp03_part1`) + `exams/exam_03_context_retrieval` | 18 + 2 MPs + Exam 3 | Base + `--extra retrieval` | Paper 01 (*Lost in the Middle*) + Paper 02 (*RAG*) |
| **Ola 6** | `week_04_advanced_retrieval` (7 PS + `mp03_part2`) + `week_05_rag_grounding` (8 PS + `mp04a`) + `exams/exam_04_rag_grounding` | 15 + 2 MPs + Exam 4 | Base + `--extra retrieval` | Paper 02 (*RAG*) + Paper 03 (*Self-RAG*) |
| **Ola 7** | `week_06_agentic_graph_rag` (10 PS + `mp04b`) + `week_07_tool_specs` (7 PS + `mp05_part1`) + `exams/exam_05_agentic_rag_tools` | 17 + 2 MPs + Exam 5 | Base | Paper 03 (*Self-RAG*) |
| **Ola 8** | `week_08_tool_execution` (6 PS + `mp05_part2`) + `week_09_agent_loop` (8 PS + `mp06` + `mp07`) + `exams/exam_06_loops_concurrency` | 14 + 3 MPs + Exam 6 | Base + `--extra agents` | Paper 04 (*ReAct*) + Paper 05 (*MemGPT*) |
| **Ola 9** | `week_10_coding_agents` (10 PS + `mp09`) + `week_11_multi_agent` (13 PS + `mp08`) + `exams/exam_07_coding_multiagent` | 23 + 2 MPs + Exam 7 | Base | Paper 05 (*MemGPT*) + Paper 07 (*Self-Consistency*) |
| **Ola 10** | `week_12_mcp_sandboxing` (6 PS + `minilab_12`) + `week_13_evals_tracing` (8 PS + `mp10`) + `exams/exam_08_mcp_evals` | 14 + 2 MPs + Exam 8 | Base + `--extra agents` | Paper 06 (*LLM-as-a-Judge*) |
| **Ola 11** | `week_14_security_cost` (8 PS + `minilab_14`) + `week_15_distributed_prod` (6 PS + `minilab_15`) | 14 + 2 Mini-Labs | Base + `--extra retrieval` | Paper 08 (*Indirect Prompt Injection*) + Paper 09 (*FrugalGPT*) |
| **Ola 12** | `week_16_sft_lora` (3 labs) + `week_17_rl_grpo` (`lab_17_01` + `mp11`) + `week_18_weight_space` (2 labs + `capstone`) + `exams/exam_09_prod_posttraining` | 6 + 2 MPs + Exam 9 | Base + `--extra posttraining` | Síntesis Unidad VI–VII |

---

## 4. Prompt Maestro Listo para Copiar y Pegar en Gemini 4 Hydrogen (Max Thinking)

Selecciona **Gemini 4 Hydrogen** con **Max Thinking** activado, abre el workspace `/home/edo/ai/Proyectos/cs480-agentic-engineering` y pega este prompt cambiando únicamente `<NÚMERO_DE_OLA>`:

```markdown
Activa el skill `hydrogen-lab-generator` y ejecuta completa la **Ola <NÚMERO_DE_OLA>** definida en `docs/GENERATION_PLAN_HYDROGEN.md`.

Requisitos obligatorios de ejecución:
1. Toma como estándar exacto de calidad `week_01_model_apis/ps_001_parse_model_json/`, `week_01_model_apis/lectures/session_01_structured_json_extraction/` y el catálogo `docs/course_manifest.json`.
2. Para cada cápsula teórica en `<semana>/lectures/session_XX_.../` de la ola, genera los 3 archivos completos para **OpenMAIC** (`slides_and_whiteboard.md` cronometrado en 20 min con diagramas/pizarra y cero muros de texto, `openmaic_prompt.md` con guion multi-agente Profesor + Estudiante escéptico, y `lightning_quiz.json` con `"status": "ready"` y 2–3 preguntas relámpago).
3. Para cada ejercicio y Machine Problem de la ola, genera los 4 archivos completos (`README.md`, `starter.py`, `solution.py`, `test_solution.py`) respetando estrictamente su modo (`implement`, `debug`, `optimize`, `repair session`, `write tests` o `live` con mocks offline deterministas).
4. Si la ola incluye una Prueba Quincenal en `exams/`, genera sus 3 estaciones completas (`station_1_bug_autopsy.md` con guía oculta/rúbrica en `solution_notes.md`, `station_2_tradeoffs.md`, y `station_3_code_surgery/` con `starter.py`, `solution.py` y `test_surgery.py`).
5. Conecta explícitamente las cápsulas OpenMAIC, los enunciados y los casos borde con los papers correspondientes en `readings/`.
6. Verifica cada carpeta de código ejecutando:
   - `CS480_TEST_SOLUTION=1 uv run pytest <carpeta> -v -m "not live"` (debe pasar 100% en verde)
   - `uv run pytest <carpeta> -v -m "not live"` (debe fallar en rojo sobre `starter.py` tal como lo verá el estudiante)
   - `uv run ruff check <carpeta>`
7. Al terminar la ola, ejecuta `uv run python scripts/check_progress.py` para confirmar el avance de clases OpenMAIC, ejercicios, MPs y exámenes en el tablero.
```

> **Tip Pro en Antigravity:** Si quieres acelerar la generación completa usando múltiples agentes **Gemini 4 Hydrogen (Max Thinking)** en paralelo, puedes usar `/goal` para que avance ola tras ola sin detenerse hasta marcar `170/170`, `18/18` y `9/9` en `scripts/check_progress.py`, o `/teamwork` / `/swarm` asignando una ola independiente por worker (las carpetas de cada semana están completamente desacopladas entre sí, por lo que no hay conflictos de edición).
