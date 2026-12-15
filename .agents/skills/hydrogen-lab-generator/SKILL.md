---
name: hydrogen-lab-generator
description: >-
  Procedimiento estandarizado para que Gemini 4 Hydrogen (Max Thinking) genere y
  verifique lotes de Problem Sets, Machine Problems y Pruebas Quincenales de CS-480
  con calidad de producción y tests deterministas 100% verificados. Úsalo al
  construir o completar los laboratorios del repositorio.
---

# Generador de Laboratorios CS-480 (Gemini 4 Hydrogen — Max Thinking)

Sigue exactamente estos pasos para cada lote de ejercicios asignado:

## Paso 1: Inspección de Contrato y Plantillas Canónicas
1. Lee [`docs/GENERATION_PLAN_HYDROGEN.md`](../../../docs/GENERATION_PLAN_HYDROGEN.md), la cápsula OpenMAIC canónica [`week_01_model_apis/lectures/session_01_structured_json_extraction/`](../../../week_01_model_apis/lectures/session_01_structured_json_extraction/) y el ejercicio canónico [`week_01_model_apis/ps_001_parse_model_json/`](../../../week_01_model_apis/ps_001_parse_model_json/).
2. Si la semana tiene un paper asignado en [`readings/README.md`](../../../readings/README.md), alinea las cápsulas OpenMAIC, la terminología, métricas y casos borde del laboratorio con dicho paper.
3. Por cada sesión en `<semana>/lectures/session_XX_.../`, genera sus 3 archivos para **OpenMAIC** (`slides_and_whiteboard.md` de 20 min, `openmaic_prompt.md` y `lightning_quiz.json` con `"status": "ready"`).

## Paso 2: Archivos Obligatorios por Ejercicio
Cada subcarpeta de ejercicio debe quedar con estos 4 archivos completos:
1. `README.md`:
   - Enunciado conciso Anti-TDAH: **Objetivo en 2 líneas**, **Contexto de producción**, **Especificación de firmas**, **Ejemplo I/O**, **Casos borde** y **Comando exacto de `pytest`**.
2. `starter.py`:
   - Para `implement`: Firmas con *type hints* estrictos, docstrings claros y `raise NotImplementedError(...)`.
   - Para `debug` / `repair session`: Implementación realista con el **bug silencioso inyectado** (corre sin errores obvios de sintaxis, pero falla en casos sutiles reales).
   - Para `optimize`: Implementación ingenua funcional ($O(N^2)$, sin caché o que excede el presupuesto de tokens/llamadas) que el estudiante debe optimizar.
3. `solution.py`:
   - Implementación limpia, idiomática, tipada y de referencia que cumple todas las restricciones funcionales y de rendimiento.
4. `test_solution.py`:
   - Importa dinámicamente `solution` cuando `os.environ.get("CS480_TEST_SOLUTION") == "1"` y `starter` por defecto (igual que en `ps_001_parse_model_json/test_solution.py`), permitiendo tanto auditar el curso automáticamente como evaluar el trabajo del estudiante en `starter.py`.
   - Mínimo **6 a 10 tests deterministas offline** cubriendo camino feliz, entradas malformadas, casos borde y restricciones del modo (`debug` / `optimize`).
   - Si el problema es `live`, incluye mocks deterministas para los tests base y añade 1–2 tests reales marcados con `@pytest.mark.live` que se salten limpiamente si no hay API key configurada.

## Paso 3: Doble Verificación Automática (Obligatoria)
Por cada ejercicio generado, ejecuta ambos comandos antes de continuar:
1. **Verificar que `solution.py` pasa al 100% en verde:**
   ```bash
   CS480_TEST_SOLUTION=1 uv run pytest <carpeta_ejercicio> -v -m "not live"
   ```
2. **Verificar que `starter.py` falla limpiamente (rojo esperado para el estudiante):**
   ```bash
   uv run pytest <carpeta_ejercicio> -v -m "not live"
   ```
   *(Debe fallar con `NotImplementedError` en `implement`, con el fallo silencioso en `debug`, o con la cota de métrica en `optimize`).*
3. **Verificar estilo y tipos:**
   ```bash
   uv run ruff check <carpeta_ejercicio>
   ```
