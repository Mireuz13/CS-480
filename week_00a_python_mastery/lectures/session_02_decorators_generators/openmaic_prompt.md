# Configuración Lista para OpenMAIC — Módulo 0A (`week_00a_python_mastery`) · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica decoradores parametrizados con estado (LRU/TTL y rate limit con @wraps), pipelines lazy en memoria O(1) (yield, yield from, islice, batched) y generación de Tool Specs con functools.partial e inspect.signature.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 cuestiona por qué se necesitan 3 niveles de funciones en un decorador con parámetros, propone usar time.time() para medir TTL y sugiere lambdas dentro de un bucle for en vez de functools.partial, forzando la traza en pizarra de relojes monotónicos y late binding.

Estructura estricta:
- Escena 1 (2 min): OOM Kill al cargar 50 GB con listas y Tool Specs rotos por olvidar @functools.wraps.
- Escena 2 (6 min): Analogía de cinta transportadora O(1) + etiqueta transparente @wraps + diagrama Mermaid del pipeline.
- Escena 3 (6 min): Anatomía de 3 niveles de un decorador con TTL, yield from / batched e intervención de Sofía sobre time.time() y late binding.
- Escena 4 (4 min): Los 3 casos borde letales (perder firma sin @wraps, re-iterar generador agotado y claves posicionales vs keyword en caché).
- Escena 5 (2 min): Pregunta relámpago sobre islice en stream perezoso y transición directa a week_00a_python_mastery/py_05_decorators_with_state/starter.py .. py_07_closures_and_partials/starter.py.
```
