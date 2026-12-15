# Guía del Estudiante CS-480: Flujo en Antigravity y Visual Studio Code

Este repositorio está diseñado para que puedas cursar **CS-480: Ingeniería de Sistemas Agénticos y Producción** de principio a fin usando **Google Antigravity** o **Visual Studio Code** con cero fricción de configuración.

---

## 1. Requisitos e Instalación en 60 Segundos

> **¿Nunca has programado o nunca has usado una terminal?** Sigue primero la guía paso a paso [`week_00_python_from_zero/GUIA_TERMINAL_E_INSTALACION.md`](../week_00_python_from_zero/GUIA_TERMINAL_E_INSTALACION.md) y luego el [Módulo 00: Python desde Cero](../week_00_python_from_zero/README.md). Cuando termines su mini-proyecto (`mp00_rule_based_chatbot`), estarás listo para el Módulo 0A.

Solo necesitas **Python 3.11+** y **[`uv`](https://docs.astral.sh/uv/)**:

```bash
# 1. Instalar uv (si aún no lo tienes)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. Entrar al repositorio y sincronizar el entorno base + herramientas de desarrollo
cd cs480-agentic-engineering
uv sync --extra dev

# 3. Verificar que todo funciona corriendo el tablero del curso
uv run python scripts/check_progress.py
```

### Instalar extras según avances de Unidad
Para mantener el entorno rápido y liviano, las librerías pesadas están separadas por unidad:
- **Unidades I–II (Tokenizers, Embeddings y PyTorch):** `uv sync --extra dev --extra retrieval`
- **Unidades IV–V (OpenAI Agents SDK, LangGraph, MCP):** `uv sync --extra dev --extra agents`
- **Unidad VII (LoRA, QLoRA, TRL / GRPO):** `uv sync --extra dev --extra posttraining`

---

## 2. Cómo Estudiar desde Google Antigravity

1. Abre la carpeta `cs480-agentic-engineering` como Workspace en **Antigravity**.
2. Antigravity detecta automáticamente [`AGENTS.md`](../AGENTS.md) y el skill [`.agents/skills/tutor-socratico/SKILL.md`](../.agents/skills/tutor-socratico/SKILL.md), configurando al asistente como **Tutor Socrático Anti-TDAH** (nunca te hará *spoiler* de `starter.py` a menos que lo pidas explícitamente).
3. **Prompts recomendados para estudiar en Antigravity:**
   - **Cápsula teórica (20 min):** *"Usa el skill `tutor-socratico` para darme la cápsula conceptual de `week_01_model_apis/ps_001_parse_model_json`."*
   - **Lectura guiada de Paper (25 min):** *"Hagamos lectura activa de ingeniería sobre `readings/mandatory/04_ReAct_Reasoning_and_Acting_Agent.pdf` conectándolo con `ps_113`."*
   - **Pista sin spoiler durante el código:** *"Mi test `test_ignores_json_inside_think_blocks` falla en rojo. Dame una pista Nivel 1 sin escribirme la solución."*
   - **Simulacro de Prueba Quincenal (45 min):** *"Tómame `exams/exam_01_python_dsa` cronometrando estación por estación y evalúa mis respuestas al final."*

---

## 3. Cómo Estudiar desde Visual Studio Code

1. Abre la carpeta `cs480-agentic-engineering` en **VS Code** (`code .`).
2. Acepta instalar las **extensiones recomendadas** (`.vscode/extensions.json`): Python, Pylance, Ruff, Mypy, visor de PDF integrado (para leer `readings/` lado a lado con tu código) y Mermaid.
3. VS Code ya viene preconfigurado (`.vscode/settings.json`, `tasks.json`, `launch.json`) con el intérprete `.venv/bin/python`:
   - **Panel de Testing (matraz en la barra lateral):** Ejecuta y depura cualquier `test_solution.py` con 1 clic (por defecto filtra `-m "not live"` para que trabajes 100% offline sin gastar tokens).
   - **Atajo `Ctrl+Shift+B` / `Run Test Task`:** Ejecuta la tarea **`CS-480: Test Current Exercise (Offline)`** directamente sobre la carpeta del archivo que tengas abierto.
   - **Depurador (`F5`):** Selecciona **`CS-480: Debug Pytest on Current Exercise`** para poner *breakpoints* en tu `starter.py` e inspeccionar variables paso a paso.
   - **Dev Containers / GitHub Codespaces:** Si prefieres contenedor aislado, `.devcontainer/devcontainer.json` levanta Python 3.12 + `uv` automáticamente.

---

## 4. Ritual de Estudio Semanal (Formato Anti-TDAH 20 / 35 / 15)

| Fase | Tiempo | Qué haces |
| :--- | :--- | :--- |
| **1. Cápsula / Paper** | **20 min** | Lee el `README.md` del ejercicio (o el paper asignado en [`readings/README.md`](../readings/README.md)). Identifica **qué se rompe en producción** sin esta técnica. |
| **2. Live Coding (`starter.py`)** | **35 min** | Abre `starter.py`, corre `uv run pytest <carpeta> -v` para verlo en **rojo** e implementa función por función corriendo `pytest` cada 5–10 minutos hasta pasar a **verde**. |
| **3. Cierre / Edge Cases** | **15 min** | Revisa tipado (`uv run mypy <carpeta>`) y estilo (`uv run ruff check <carpeta>`). Si el ejercicio es `debug` u `optimize`, anota en 2 líneas cuál era la causa raíz o el cuello de botella. |

---

## 5. Tipos de Ejercicios que Encontrarás

- **`implement` / `agent loop`:** Construyes desde las firmas tipadas en `starter.py` hasta pasar el 100% de `test_solution.py`.
- **`debug` / `repair session`:** `starter.py` ya viene escrito y *parece* funcionar, pero esconde un **bug silencioso de producción**. Debes diagnosticarlo y repararlo sin romper los demás tests.
- **`optimize`:** Tu código no solo debe dar la respuesta correcta, sino cumplir **presupuestos estrictos** (tokens máximos, número de llamadas al LLM, complejidad $O(N \log K)$ o *cache hit rate*).
- **`live`:** Todos incluyen tests con *mocks* para aprobar 100% offline. Si configuras tu `.env` (copiando `.env.example`), puedes correr además las pruebas reales quitando `-m "not live"`.
