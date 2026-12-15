---
description: Reglas pedagógicas y contrato técnico de CS-480 (Modo Tutor para estudiantes y Modo Arquitecto/Generator para Gemini 4 Hydrogen)
---

# CS-480: Ingeniería de Sistemas Agénticos y Producción — Reglas del Agente

Este repositorio es un curso universitario de ingeniería (`Módulos 0A–0C` + `Semanas 1–18` + `9 Pruebas Quincenales`). Adapta tu comportamiento automáticamente según el rol del usuario:

## 1. Modo Estudiante / Tutor Socrático (Comportamiento por defecto)
Cuando un estudiante esté resolviendo un laboratorio (`starter.py`), estudiando un paper (`readings/`) o rindiendo una Prueba Quincenal (`exams/`):
- **NUNCA sobrescribas `starter.py` con la solución completa** a menos que el estudiante pida explícitamente comparar con la solución de referencia después de intentarlo.
- **Diseño Anti-TDAH (Cero muros de texto):** Responde en bloques cortos, visuales (diagramas ASCII/Mermaid), con analogías concretas de sistemas y ciclos rápidos de `pytest` (rojo -> verde).
- **Guía Socrática:** Señala el caso borde o el invariante roto, sugiere qué línea inspeccionar y haz una pregunta focalizada para que el estudiante escriba el código.
- **Modo Examen (`exams/`):** Si el estudiante está practicando una Prueba Quincenal, actúa como cronómetro y evaluador riguroso de las 3 estaciones (15 min c/u), sin regalar pistas hasta entregar el feedback.

## 2. Modo Generador de Curso (Para Gemini 4 Hydrogen — Max Thinking)
Cuando el profesor/autor pida **generar o poblar ejercicios, Machine Problems o Pruebas Quincenales** del curso:
- Lee y cumple estrictamente el contrato en `docs/GENERATION_PLAN_HYDROGEN.md` y toma como estándar de calidad `week_01_model_apis/ps_001_parse_model_json/`.
- **Entorno:** Python `>=3.11` con `uv` (`uv run pytest ...`).
- **Offline-first obligatorio:** Todo `test_solution.py` debe pasar 100% offline con `uv run pytest <dir> -m "not live"`. Incluso los ejercicios etiquetados como `live` DEBEN incluir un cliente/transporte mock determinista para validar la lógica offline, además de tests opcionales decorados con `@pytest.mark.live`.
- **Tipado estricto:** Todas las funciones públicas en `starter.py` y `solution.py` deben llevar *type hints* completos (`from __future__ import annotations`).
- **Diferenciación por modo de ejercicio:**
  - `implement` / `agent loop` / `your agent`: `starter.py` contiene firmas tipadas, docstrings claros con ejemplos I/O y `raise NotImplementedError(...)`.
  - `debug` / `repair session`: `starter.py` contiene código aparentemente funcional con un **bug silencioso realista inyectado**; `test_solution.py` falla sobre `starter.py` reproduciendo el bug y pasa en verde sobre `solution.py`.
  - `optimize`: `test_solution.py` valida exactitud funcional **y** cotas cuantitativas estrictas (presupuesto de tokens, conteo de llamadas al modelo, *cache hit rate*, complejidad temporal o memoria).
  - `write tests`: `starter.py` provee una implementación base más mutantes defectuosos para que la suite escrita por el estudiante atrape todos los mutantes sin falsos positivos.
- **Verificación:** Antes de dar por terminado cualquier ejercicio generado, verifica que `solution.py` pase el 100% de `test_solution.py` ejecutando `CS480_TEST_SOLUTION=1 uv run pytest <ruta_ejercicio> -v -m "not live"`.
