# Notebooks Interactivos del Módulo 00

Un notebook por ejercicio (y uno para el mini-proyecto). Cada uno explica la idea con ejemplos que puedes ejecutar y cambiar, trae prácticas cortas con verificación inmediata (✅ cuando está bien) y una solución escondida, y termina corriendo las pruebas del ejercicio real. Si nunca has usado un notebook, empieza por el 01: explica cómo funcionan.

| Notebook | Ejercicio | Colab |
| :--- | :--- | :--- |
| [Notebook 01 · Tu primer programa](./01_primer_programa.ipynb) | [`py0_01_first_program`](../py0_01_first_program/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/01_primer_programa.ipynb) |
| [Notebook 02 · Variables y tipos](./02_variables_y_tipos.ipynb) | [`py0_02_variables_and_types`](../py0_02_variables_and_types/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/02_variables_y_tipos.ipynb) |
| [Notebook 03 · Trabajar con texto](./03_textos.ipynb) | [`py0_03_strings`](../py0_03_strings/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/03_textos.ipynb) |
| [Notebook 04 · Tomar decisiones](./04_decisiones.ipynb) | [`py0_04_conditionals`](../py0_04_conditionals/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/04_decisiones.ipynb) |
| [Notebook 05 · Repetir con ciclos](./05_ciclos.ipynb) | [`py0_05_loops`](../py0_05_loops/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/05_ciclos.ipynb) |
| [Notebook 06 · Funciones a fondo](./06_funciones.ipynb) | [`py0_06_functions`](../py0_06_functions/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/06_funciones.ipynb) |
| [Notebook 07 · Listas](./07_listas.ipynb) | [`py0_07_lists`](../py0_07_lists/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/07_listas.ipynb) |
| [Notebook 08 · Diccionarios y conjuntos](./08_diccionarios_y_conjuntos.ipynb) | [`py0_08_dicts_and_sets`](../py0_08_dicts_and_sets/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/08_diccionarios_y_conjuntos.ipynb) |
| [Notebook 09 · Leer errores sin miedo](./09_leer_errores.ipynb) | [`py0_09_reading_errors`](../py0_09_reading_errors/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/09_leer_errores.ipynb) |
| [Notebook 10 · Manejar errores](./10_manejar_errores.ipynb) | [`py0_10_exceptions`](../py0_10_exceptions/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/10_manejar_errores.ipynb) |
| [Notebook 11 · Clases y objetos](./11_clases_y_objetos.ipynb) | [`py0_11_classes_and_objects`](../py0_11_classes_and_objects/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/11_clases_y_objetos.ipynb) |
| [Notebook 12 · Archivos y módulos](./12_archivos_y_modulos.ipynb) | [`py0_12_files_and_modules`](../py0_12_files_and_modules/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/12_archivos_y_modulos.ipynb) |
| [Notebook 13 · Mini-proyecto: tu primer bot](./13_mini_proyecto_bot.ipynb) | [`mp00_rule_based_chatbot`](../mp00_rule_based_chatbot/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00_python_from_zero/notebooks/13_mini_proyecto_bot.ipynb) |

## Cómo abrirlos

**En Google Colab (sin instalar nada):** usa el enlace "Abrir en Colab". La primera celda descarga el curso e instala `pytest`; ejecútala antes que las demás.

**En tu computador**, desde la raíz del curso (después de la [guía de instalación](../../week_00_python_from_zero/GUIA_TERMINAL_E_INSTALACION.md)):

```bash
uv run --with jupyterlab jupyter lab
```

También puedes abrirlos directamente en VS Code con la extensión de Jupyter, eligiendo el Python de `.venv` como *kernel*.

## Cómo se usan

1. Ejecuta las celdas **en orden** con `Shift + Enter`.
2. En cada **✍️ Tu turno**, escribe tu código en la celda y ejecuta la celda de verificación que sigue.
3. La solución está escondida en "💡 Ver una posible solución": ábrela solo después de intentarlo.
4. Al final, completa el `starter.py` del ejercicio y ejecuta la última celda para correr sus pruebas.

## Para quien mantiene el curso

`scripts/check_notebooks.py` ejecuta todos los notebooks de punta a punta (reemplazando cada práctica por su solución) y falla si alguna celda lanza un error:

```bash
uv run python scripts/check_notebooks.py
```
