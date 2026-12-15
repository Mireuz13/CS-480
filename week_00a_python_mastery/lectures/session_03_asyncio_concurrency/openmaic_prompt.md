# Configuración Lista para OpenMAIC — Módulo 0A (`week_00a_python_mastery`) · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica concurrencia estructurada en Python con asyncio.TaskGroup, Semaphore, Queue, propagación segura de CancelledError y la matriz de decisión Event Loop vs ThreadPoolExecutor vs ProcessPoolExecutor frente al GIL.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 desafía al profesor afirmando que usar 16 threads en ThreadPoolExecutor debería acelerar 16x un tokenizador/cálculo CPU en Python puro, forzando la explicación visual en pizarra del GIL como candado único.

Estructura estricta:
- Escena 1 (2 min): Fallos en producción (429 sin Semaphore, tareas zombies sin TaskGroup, Event Loop congelado por CPU-bound).
- Escena 2 (6 min): Árbol de decisión Mermaid (Async vs Threads vs Processes) y analogía del chef vs salas con micrófono único (GIL).
- Escena 3 (6 min): Traza paso a paso de cancelación automática en TaskGroup, regla de re-lanzar CancelledError y debate con Mateo sobre el GIL.
- Escena 4 (4 min): Los 3 casos borde silenciosos (tragar CancelledError, Queue sin maxsize/task_done y PicklingError en ProcessPoolExecutor).
- Escena 5 (2 min): Pregunta relámpago combinando Semaphore + TaskGroup + ProcessPoolExecutor y puente a week_00a_python_mastery/py_08_asyncio_primitives/starter.py y py_09_threads_vs_processes/starter.py.
```
