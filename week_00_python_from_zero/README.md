# Módulo 00: Python desde Cero (`week_00_python_from_zero`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.

> **¿Para quién es?** Para quien **nunca ha programado**. No supone nada: parte en "qué es un programa" y termina justo en el nivel que el Módulo 0A (`week_00a_python_mastery`) da por sabido: funciones, listas, diccionarios, errores, clases y archivos.
> **¿Ya programas en Python?** Si resuelves `mp00_rule_based_chatbot` sin mirar las lecciones, sáltate este módulo y empieza en [`week_00a_python_mastery`](../week_00a_python_mastery/README.md).

## Paso 0: Prepara tu Computador (30 min, una sola vez)

Sigue **[`GUIA_TERMINAL_E_INSTALACION.md`](./GUIA_TERMINAL_E_INSTALACION.md)**: qué es la terminal, cómo instalar `uv` (que instala Python por ti), cómo abrir el curso en VS Code y cómo correr tu primera prueba. Si al final ves `13 failed` en rojo, ¡todo está funcionando! Ese rojo es tu punto de partida.

## Cómo Funciona Cada Ejercicio

```text
  1. Lee el README.md del ejercicio         (qué hay que hacer, con ejemplos)
  2. Abre starter.py                        (funciones con "raise NotImplementedError")
  3. Corre la prueba ──▶ ROJO ✗             (normal: aún no escribes nada)
  4. Escribe UNA función ──▶ corre la prueba otra vez
  5. Repite hasta que todo esté VERDE ✓
  6. Solo entonces, si quieres, compara con solution.py
```

## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Notebooks Interactivos

- **13 notebooks** (uno por ejercicio y uno para el mini-proyecto) para aprender probando: ejemplos que ejecutas y cambias, prácticas con verificación inmediata y, al final, las pruebas del ejercicio real. Se abren en Google Colab sin instalar nada. Ver **[`notebooks/`](./notebooks/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`py0_01_first_program`](./py0_01_first_program/) | `py0_01_first_program` | `implement` | `stdlib` | `intro` | Tus primeras funciones: `return` vs `print`, texto con f-strings y el ciclo rojo → verde de `pytest`. |
| [`py0_02_variables_and_types`](./py0_02_variables_and_types/) | `py0_02_variables_and_types` | `implement` | `stdlib` | `intro` | Variables, operadores y tipos básicos (`int`, `float`, `str`, `bool`); convertir texto en números. |
| [`py0_03_strings`](./py0_03_strings/) | `py0_03_strings` | `implement` | `stdlib` | `intro` | Trabajar con texto: métodos, índices, cortes (*slices*), `split` y palíndromos. |
| [`py0_04_conditionals`](./py0_04_conditionals/) | `py0_04_conditionals` | `implement` | `stdlib` | `intro` | Tomar decisiones con `if / elif / else`, comparaciones y `and / or / not` (incluye notas chilenas 1.0–7.0). |
| [`py0_05_loops`](./py0_05_loops/) | `py0_05_loops` | `implement` | `stdlib` | `intro` | Repetir con `for`, `range` y `while`; el patrón del acumulador. |
| [`py0_06_functions`](./py0_06_functions/) | `py0_06_functions` | `implement` | `stdlib` | `intro` | Parámetros por defecto, devolver dos valores, reutilizar funciones y pasar funciones como valores. |
| [`py0_07_lists`](./py0_07_lists/) | `py0_07_lists` | `implement` | `stdlib` | `intro` | Listas: filtrar, transformar, ordenar, comprensiones y la trampa del alias (copiar vs. compartir). |
| [`py0_08_dicts_and_sets`](./py0_08_dicts_and_sets/) | `py0_08_dicts_and_sets` | `implement` | `stdlib` | `intro` | Diccionarios (clave → valor) y conjuntos; el patrón "contar cosas". |
| [`py0_09_reading_errors`](./py0_09_reading_errors/) | `py0_09_reading_errors` | `debug` | `stdlib` | `intro` | Leer *tracebacks* y salidas de `pytest` para cazar 4 bugs ya escritos (tu primer ejercicio `debug`). |
| [`py0_10_exceptions`](./py0_10_exceptions/) | `py0_10_exceptions` | `implement` | `stdlib` | `intro` | Manejar errores con `try / except` y lanzar los tuyos con `raise`. |
| [`py0_11_classes_and_objects`](./py0_11_classes_and_objects/) | `py0_11_classes_and_objects` | `implement` | `stdlib` | `intro` | Clases, `__init__`, atributos y métodos: un `Mensaje` y una `Conversacion` como las de un chat con un LLM. |
| [`py0_12_files_and_modules`](./py0_12_files_and_modules/) | `py0_12_files_and_modules` | `implement` | `stdlib` | `intro` | Leer y escribir archivos con `with open`, y usar `import` (`math`, `datetime`, `pathlib`). |

## Mini-Proyecto

| Carpeta | Proyecto | Descripción |
| :--- | :--- | :--- |
| [`mp00_rule_based_chatbot`](./mp00_rule_based_chatbot/) | **MP0: Tu Primer Bot de Reglas** | Un chatbot por palabras clave con historial, `/ayuda`, estadísticas y reglas cargadas desde archivo. Junta todo el módulo y lo puedes usar en la terminal. |

## ¿Qué Viene Después? (puente al Módulo 0A)

| Lo que aprendiste aquí | Dónde lo vas a profundizar en 0A |
| :--- | :--- |
| Clases con `__init__` y métodos (`py0_11`) | `py_01_data_model_dunders`: que `len(obj)` y `obj[0]` funcionen en tus clases |
| Copiar listas para no compartirlas (`py0_07`) | `py_01`: copia defensiva dentro de `TokenBuffer` |
| Funciones como valores (`py0_06`) | `py_05_decorators_with_state` y `py_07_closures_and_partials` |
| `try / except / raise` (`py0_10`) | `py_10_exception_hierarchy`: tus propias familias de errores |
| `with open(...)` y `Path` (`py0_12`) | `py_04_context_managers` y `py_12_file_io_and_pathlib` |

> **Sobre los nombres:** en este módulo las funciones están en español (`saludar`, `contar_vocales`) para que leas el código sin traducir. Desde el Módulo 0A el curso usa nombres en inglés, como se hace en la industria; las palabras de Python (`if`, `for`, `return`) son en inglés desde el primer día.

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_00_python_from_zero -m 'not live'

# Correr solo un ejercicio (cambia la carpeta)
uv run pytest week_00_python_from_zero/py0_01_first_program -v
```
