# Configuración Lista para OpenMAIC — Módulo 0A (`week_00a_python_mastery`) · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica cómo el Modelo de Datos de Python blinda sistemas LLM en producción usando dunders (TokenBuffer), Protocol + Generic[T], @dataclass(frozen=True, slots=True) y context managers sync/async.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 desafía al profesor proponiendo usar herencia rígida ABC en vez de typing.Protocol y clases mutables normales en caché en lugar de frozen=True + slots=True, forzando la demostración en pizarra sobre duck typing estructural y corrupción de cubetas hash.

Estructura estricta:
- Escena 1 (2 min): Los 4 fallos en producción sin contratos de Python (slices rotos, acoplamiento a clientes, RAM en __dict__, fugas de presupuesto).
- Escena 2 (6 min): Modelo visual de los 4 contratos y la analogía del chasis USB-C modular.
- Escena 3 (6 min): Traza paso a paso en pizarra (__getitem__ con slice, Protocol, __aexit__) + refutación a Mateo.
- Escena 4 (4 min): Los 3 casos borde silenciosos (NotImplemented en __add__, campos list en dataclass frozen, return True en __exit__).
- Escena 5 (2 min): Quiz relámpago en pantalla y transición directa a week_00a_python_mastery/py_01_data_model_dunders/starter.py .. py_04_context_managers/starter.py.
```
