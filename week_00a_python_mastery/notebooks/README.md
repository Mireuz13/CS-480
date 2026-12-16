# Notebooks Interactivos del Módulo 0A

Un notebook por ejercicio. Cada uno muestra el concepto en acción (con el porqué en sistemas agénticos), trae prácticas parecidas pero distintas al ejercicio, con verificación inmediata y solución escondida, y termina corriendo las pruebas del ejercicio real sobre tu `starter.py`.

| Notebook | Ejercicio | Colab |
| :--- | :--- | :--- |
| [Notebook 0A·01 · El modelo de datos de Python (dunders)](./01_modelo_de_datos_dunders.ipynb) | [`py_01_data_model_dunders`](../py_01_data_model_dunders/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/01_modelo_de_datos_dunders.ipynb) |
| [Notebook 0A·02 · Protocolos y genéricos](./02_protocolos_y_genericos.ipynb) | [`py_02_protocols_and_generics`](../py_02_protocols_and_generics/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/02_protocolos_y_genericos.ipynb) |
| [Notebook 0A·03 · Dataclasses, inmutabilidad y slots](./03_dataclasses_y_slots.ipynb) | [`py_03_dataclasses_and_slots`](../py_03_dataclasses_and_slots/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/03_dataclasses_y_slots.ipynb) |
| [Notebook 0A·04 · Context managers](./04_context_managers.ipynb) | [`py_04_context_managers`](../py_04_context_managers/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/04_context_managers.ipynb) |
| [Notebook 0A·05 · Decoradores con estado](./05_decoradores_con_estado.ipynb) | [`py_05_decorators_with_state`](../py_05_decorators_with_state/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/05_decoradores_con_estado.ipynb) |
| [Notebook 0A·06 · Generadores y pipelines](./06_generadores_y_pipelines.ipynb) | [`py_06_generators_and_pipelines`](../py_06_generators_and_pipelines/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/06_generadores_y_pipelines.ipynb) |
| [Notebook 0A·07 · Closures, partial e introspección](./07_closures_partial_e_introspeccion.ipynb) | [`py_07_closures_and_partials`](../py_07_closures_and_partials/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/07_closures_partial_e_introspeccion.ipynb) |
| [Notebook 0A·08 · asyncio: concurrencia estructurada](./08_asyncio.ipynb) | [`py_08_asyncio_primitives`](../py_08_asyncio_primitives/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/08_asyncio.ipynb) |
| [Notebook 0A·09 · Hilos vs. procesos](./09_hilos_vs_procesos.ipynb) | [`py_09_threads_vs_processes`](../py_09_threads_vs_processes/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/09_hilos_vs_procesos.ipynb) |
| [Notebook 0A·10 · Jerarquías de excepciones](./10_jerarquia_de_excepciones.ipynb) | [`py_10_exception_hierarchy`](../py_10_exception_hierarchy/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/10_jerarquia_de_excepciones.ipynb) |
| [Notebook 0A·11 · Logging y observabilidad](./11_logging_y_observabilidad.ipynb) | [`py_11_logging_and_observability`](../py_11_logging_and_observability/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/11_logging_y_observabilidad.ipynb) |
| [Notebook 0A·12 · Archivos seguros con pathlib](./12_archivos_seguros_pathlib.ipynb) | [`py_12_file_io_and_pathlib`](../py_12_file_io_and_pathlib/) | [Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/week_00a_python_mastery/notebooks/12_archivos_seguros_pathlib.ipynb) |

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
