# Módulo 0A: Maestría en Python (`week_00a_python_mastery`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Notebooks Interactivos

- **12 notebooks** (uno por ejercicio) con el concepto en acción, prácticas con verificación inmediata y las pruebas del ejercicio real al final. Se abren en Google Colab o con `uv run --with jupyterlab jupyter lab`. Ver **[`notebooks/`](./notebooks/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`py_01_data_model_dunders`](./py_01_data_model_dunders/) | `py_01_data_model_dunders` | `implement` | `stdlib` | `warmup` | Implementar una clase `TokenBuffer` con `__len__`, `__iter__`, `__getitem__`, `__repr__` y `__add__` para entender el protocolo de contenedores de Python. |
| [`py_02_protocols_and_generics`](./py_02_protocols_and_generics/) | `py_02_protocols_and_generics` | `implement` | `stdlib` | `warmup` | Definir interfaces estructurales con `typing.Protocol`, `TypeVar` y `Generic` (ej. un `Repository[T]` y un `ModelClient` desacoplado). |
| [`py_03_dataclasses_and_slots`](./py_03_dataclasses_and_slots/) | `py_03_dataclasses_and_slots` | `implement` | `stdlib` | `warmup` | Comparar `@dataclass(frozen=True, slots=True)` vs. clases normales en inmutabilidad, *hashing* (uso como claves de diccionario/caché) y consumo de memoria. |
| [`py_04_context_managers`](./py_04_context_managers/) | `py_04_context_managers` | `implement` | `stdlib` | `warmup` | Implementar context managers síncronos (`__enter__`/`__exit__`, `@contextmanager`) y asíncronos (`__aenter__`/`__aexit__`) para medir latencia, controlar presupuestos y asegurar limpieza de recursos. |
| [`py_05_decorators_with_state`](./py_05_decorators_with_state/) | `py_05_decorators_with_state` | `implement` | `stdlib` | `warmup` | Escribir decoradores parametrizados preservando metadatos (`functools.wraps`): caché LRU con TTL, *logging* de argumentos y *rate limiter*. |
| [`py_06_generators_and_pipelines`](./py_06_generators_and_pipelines/) | `py_06_generators_and_pipelines` | `implement` | `stdlib` | `warmup` | Construir un pipeline de procesamiento de texto en *streaming* encadenando generadores (`yield`, `yield from`, `itertools.islice`, `batched`) con memoria $O(1)$. |
| [`py_07_closures_and_partials`](./py_07_closures_and_partials/) | `py_07_closures_and_partials` | `implement` | `stdlib` | `warmup` | Usar `functools.partial`, *closures* y `inspect.signature` para inspeccionar parámetros de funciones dinámicamente (base directa para generar *Tool Specs* en `L04`). |
| [`py_08_asyncio_primitives`](./py_08_asyncio_primitives/) | `py_08_asyncio_primitives` | `implement` | `stdlib` | `warmup` | Dominar `asyncio.TaskGroup`, `asyncio.Semaphore` (control de concurrencia máxima), `asyncio.Queue` (productor-consumidor) y cancelación segura (`CancelledError`). |
| [`py_09_threads_vs_processes`](./py_09_threads_vs_processes/) | `py_09_threads_vs_processes` | `implement` | `stdlib` | `warmup` | Distinguir tareas *I/O-bound* (`asyncio` / `ThreadPoolExecutor`) vs. *CPU-bound* (`ProcessPoolExecutor`) y entender el impacto del GIL. |
| [`py_10_exception_hierarchy`](./py_10_exception_hierarchy/) | `py_10_exception_hierarchy` | `implement` | `stdlib` | `warmup` | Diseñar una jerarquía de excepciones personalizadas (`TransientError`, `PermanentError`, `BudgetExceededError`) con `ExceptionGroup` y encadenamiento (`raise ... from e`). |
| [`py_11_logging_and_observability`](./py_11_logging_and_observability/) | `py_11_logging_and_observability` | `implement` | `stdlib` | `warmup` | Configurar `logging` estructurado en JSON con `contextvars.ContextVar` para propagar un `trace_id` automáticamente entre corrutinas. |
| [`py_12_file_io_and_pathlib`](./py_12_file_io_and_pathlib/) | `py_12_file_io_and_pathlib` | `implement` | `stdlib` | `warmup` | Operaciones seguras con `pathlib.Path`: resolución de rutas relativas, prevención de *path traversal* (`resolve().is_relative_to()`) y escrituras atómicas con archivos temporales. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_00a_python_mastery -m 'not live'
```
