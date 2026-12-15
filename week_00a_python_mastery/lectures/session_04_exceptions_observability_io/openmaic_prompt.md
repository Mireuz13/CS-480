# Configuración Lista para OpenMAIC — Módulo 0A (`week_00a_python_mastery`) · Sesión 4

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica taxonomía de excepciones (TransientError, PermanentError, BudgetExceededError, ExceptionGroup, raise from), logging JSON estructurado con contextvars.ContextVar para trace_id en asyncio, y seguridad en disco con pathlib (resolve().is_relative_to()) más escritura atómica.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 propone validar path traversal buscando simplemente ".." en el string de ruta y usar Path.write_text() directo para ahorrar líneas, obligando al profesor a demostrar en pizarra la trampa de rutas absolutas, symlinks y archivos truncados a la mitad.

Estructura estricta:
- Escena 1 (2 min): Los 3 fallos reales en producción (reintentar errores permanentes, trace_id mezclados entre corrutinas y path traversal / JSON corrupto).
- Escena 2 (6 min): Diagrama Mermaid y analogía de triaje médico + pulsera RFID (ContextVar) + bóveda con esclusa atómica.
- Escena 3 (6 min): Traza de raise from / except*, patrón set/reset de ContextVar, sandbox pathlib + debate con Sofía.
- Escena 4 (4 min): Los 3 casos borde silenciosos (ruta absoluta o startswith falso, fuga sin ContextVar.reset(token) y EXDEV en os.replace entre particiones).
- Escena 5 (2 min): Pregunta relámpago de seguridad y transición directa a week_00a_python_mastery/py_10_exception_hierarchy/starter.py .. py_12_file_io_and_pathlib/starter.py.
```
