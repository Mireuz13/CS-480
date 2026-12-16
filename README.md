# CS-480: Ingeniería de Sistemas Agénticos y Producción

> **Curso universitario práctico de ingeniería de agentes de IA**, con metodología Anti-TDAH (bloques `20 / 35 / 15`), pruebas deterministas offline con `pytest`, 9 papers fundacionales integrados y soporte nativo tanto para **Google Antigravity** como para **Visual Studio Code**.

## Panorama del Curso

- **Punto de Partida para Principiantes (`Módulo 00`):** 12 ejercicios + 1 mini-proyecto para quien **nunca ha programado** (terminal, variables, `if`, bucles, funciones, listas, diccionarios, errores, clases y archivos), hasta el nivel que supone el Módulo 0A.
- **Nivelación Intensiva (`Módulos 0A–0C`):** 38 ejercicios prácticos (Maestría en Python idiomático, Algoritmos/DSA aplicados a agentes y Stack Técnico con Pydantic, `httpx`, SSE, `numpy`, SQLite y Tokenizers).
- **Núcleo de Ingeniería (`Semanas 1–15` · Unidades I–VI):** 126 *Problem Sets* (`implement`, `debug`, `optimize`, `repair session`, `agent loop`), 11 *Machine Problems* incrementales (`MP1`–`MP10`) y 3 *Mini-Labs* (MCP Sandboxed, Seguridad/Costo y Workers Distribuidos).
- **Extensión de Posgrado (`Semanas 16–18` · Unidad VII):** 6 laboratorios avanzados de Post-Entrenamiento (LoRA desde cero, destilación SFT con *loss masking*, QLoRA, GRPO con recompensas verificables, *Task Vectors / TIES Merging* y *Activation Steering*), `MP11` (*Multi-Harness RL*) y *Honors Capstone*.
- **Evaluación Continua (`exams/`):** 9 Pruebas Quincenales de Razonamiento (Sprints de 45 min con 3 estaciones: Autopsia de Bug Silencioso, Trade-offs de Arquitectura y Cirugía de Código).
- **Lecturas Obligatorias y Complementarias (`readings/`):** 6 papers troncales obligatorios + 3 papers complementarios de producción/seguridad directamente vinculados a los laboratorios.

---

## Inicio Rápido (Antigravity o VS Code)

```bash
# 1. Sincronizar entorno virtual con uv
uv sync --extra dev

# 2. Ver el tablero general del curso
uv run python scripts/check_progress.py

# 3. Probar un ejercicio (ej. el laboratorio #01 de Semana 1)
uv run pytest week_01_model_apis/ps_001_parse_model_json/test_solution.py -v
```

- **¿Prefieres estudiar en un sitio tipo curso online?** Ejecuta `uv run python -m course_site` y abre http://127.0.0.1:8480: módulos, clases (video, diapositivas y pregunta) antes de cada ejercicio, editor con botón para correr los tests y tu progreso guardado. Detalles en **[`course_site/README.md`](./course_site/README.md)**.
- **¿Nunca has programado?** Empieza por **[`week_00_python_from_zero/`](./week_00_python_from_zero/README.md)** y su **[guía de terminal e instalación](./week_00_python_from_zero/GUIA_TERMINAL_E_INSTALACION.md)** (desde "qué es programar" hasta tu primera prueba en verde). Si prefieres aprender en el navegador, usa sus **[notebooks interactivos](./week_00_python_from_zero/notebooks/README.md)** (se abren en Google Colab); el Módulo 0A también tiene los **[suyos](./week_00a_python_mastery/notebooks/README.md)**.
- **¿Eres estudiante?** Empieza aquí: **[`docs/STUDENT_GUIDE.md`](./docs/STUDENT_GUIDE.md)** (configuración en 1 minuto para **Antigravity** y **VS Code**, ritual de estudio y uso del Tutor Socrático).
- **¿Cómo ver las Cápsulas Teóricas de 20 min en OpenMAIC?** Guía paso a paso: **[`docs/OPENMAIC_GUIDE.md`](./docs/OPENMAIC_GUIDE.md)** (cada semana incluye sus sesiones en `<semana>/lectures/`).
- **¿Vas a leer los papers de la semana?** Revisa el índice y preguntas guía: **[`readings/README.md`](./readings/README.md)**.
- **¿Vas a generar/auditar laboratorios con Gemini 4 Hydrogen (Max Thinking)?** Sigue el runbook por olas: **[`docs/GENERATION_PLAN_HYDROGEN.md`](./docs/GENERATION_PLAN_HYDROGEN.md)**.

---

## Mapa de Directorios

```text
cs480-agentic-engineering/
├── AGENTS.md                        # Reglas automáticas para Antigravity (Tutor Socrático + Generador)
├── .agents/skills/                  # Skills de Antigravity (tutor-socratico y hydrogen-lab-generator)
├── .vscode/                         # Tareas, depurador F5, pytest offline y extensiones para VS Code
├── .devcontainer/                   # Entorno reproducible para Dev Containers / Codespaces
├── pyproject.toml                   # Gestión de dependencias con uv y configuración pytest/ruff/mypy
├── docs/
│   ├── STUDENT_GUIDE.md             # Guía paso a paso para estudiantes (Antigravity & VS Code)
│   ├── GENERATION_PLAN_HYDROGEN.md  # Plan en 12 olas + prompt maestro para Gemini 4 Hydrogen
│   ├── course_manifest.json         # Catálogo estructurado de los 170 ejercicios, 18 MPs y 9 exámenes
│   └── syllabus/                    # Syllabus oficial CS-480
├── readings/
│   ├── README.md                    # Guía de lectura activa (25 min) y conexión paper -> código
│   ├── mandatory/                   # 6 papers obligatorios (Lost in the Middle, RAG, Self-RAG, ReAct, MemGPT, LLM-Judge)
│   └── complementary/               # 3 papers complementarios (Self-Consistency, Prompt Injection, FrugalGPT)
├── exams/                           # 9 Pruebas Quincenales (3 estaciones de 15 min cada una)
├── scripts/
│   ├── check_progress.py            # Dashboard CLI de progreso del estudiante y cobertura del curso
│   └── scaffold_course.py           # Generador idempotente del árbol de directorios
├── week_00_python_from_zero/        # Módulo 00: Python desde cero para principiantes (12 ejercicios + MP0)
├── week_00a_python_mastery/         # Módulo 0A: 12 ejercicios de Python avanzado (stdlib)
├── week_00b_algorithms_dsa/         # Módulo 0B: 12 algoritmos fundamentales para agentes (stdlib)
├── week_00c_stack_warmup/           # Módulo 0C: 14 ejercicios del stack técnico
└── week_01_model_apis/ ... week_18_weight_space/   # Semanas 1 a 18 (Problem Sets + Machine Problems)
```
