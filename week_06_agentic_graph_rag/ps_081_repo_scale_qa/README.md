# #81 — Answer From a Repo That Does Not Fit *(Repo-Scale QA)*

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `hard`
- **Cápsula asociada:** [`session_03_multihop_crag`](../lectures/session_03_multihop_crag/slides_and_whiteboard.md)

## Objetivo
Responder preguntas técnicas sobre un **repositorio que no cabe entero en la ventana de contexto**:
1. Construir primero un **mapa estructural ligero** del repositorio (`RepoMapEntry`: ruta normalizada + lista de símbolos `def`/`class`/constantes sin cuerpos completos).
2. Permitir que el navegante (`RepoNavigatorProtocol`) elija qué rutas y rangos de líneas inspeccionar.
3. Aplicar **confinamiento estricto de rutas** (rechazar `../etc/passwd`, rutas absolutas o archivos inexistentes fuera del repo) y un **presupuesto duro de caracteres/tokens** al leer archivos reales para construir una respuesta citada por ruta.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_081_repo_scale_qa/test_solution.py -v -m "not live"
```
