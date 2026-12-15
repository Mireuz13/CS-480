# Configuración Lista para OpenMAIC — Módulo 0C (`week_00c_stack_warmup`) · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica con ejemplos de fallos reales las 6 piezas base del stack defensivo: Pydantic v2 (BaseModel, Field, model_validate_json, model_json_schema) vs TypedDict, streaming O(1) con yield, asyncio.gather con wait_for individual, @retry con exponential backoff (1s, 2s, 4s), parsing de JSON sucio y JSON Schema manual.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 desafía al profesor proponiendo usar solo TypedDict + json.loads() en vez de Pydantic v2, y envolver todo asyncio.gather en un único wait_for global, forzando la demostración en pizarra de por qué TypedDict no valida en runtime y por qué el timeout debe aislarse por tarea.

Estructura estricta:
- Escena 1 (2 min): Qué explota a las 3 AM en producción (TypedDict aceptando tipos rotos, gather colgado, @retry sin backoff, JSON en Markdown).
- Escena 2 (6 min): Diagrama Mermaid de la cadena de supervivencia y analogía de la planta con válvulas de aislamiento.
- Escena 3 (6 min): Comparativa en pizarra TypedDict vs BaseModel, wait_for individual vs global, JSON Schema de buscar_orden, y refutación a Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (extra="ignore" y typos en Pydantic, @retry sobre errores no recuperables, regex greedy y "required" faltante en JSON Schema).
- Escena 5 (2 min): Quiz relámpago en pantalla y transición directa a week_00c_stack_warmup/w00_01_pydantic_typing/starter.py .. w00_06_manual_json_schema/starter.py.
```
