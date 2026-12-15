# Configuración Lista para OpenMAIC — Módulo 0C (`week_00c_stack_warmup`) · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en pizarra cómo usar httpx.AsyncClient con Authorization: Bearer y connection pooling, diferenciar el manejo de códigos 200, 400, 429 (Retry-After) y 500, leer streams Server-Sent Events (data: {...}) manejando buffers parciales de líneas TCP, e inspeccionar usage, stop_reason y content en una petición POST cruda sin SDK.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 cuestiona al profesor diciendo que no hace falta bufferizar líneas en SSE porque cada chunk HTTP trae un JSON completo, y pregunta por qué aprender POST crudo si ya existen SDKs oficiales, forzando la traza en pizarra de fragmentos TCP partidos y campos ocultos del payload.

Estructura estricta:
- Escena 1 (2 min): Fallos reales a las 3 AM (requests bloqueando asyncio, 400 reintentado en loop, chunk TCP partido a mitad de JSON, stop_reason truncado silencioso).
- Escena 2 (6 min): Diagrama Mermaid del semáforo HTTPX + buffer SSE y analogía de la torre ferroviaria + cinta de teletipo.
- Escena 3 (6 min): Traza paso a paso de chunk_1 + chunk_2 reconstruyendo el evento SSE, autopsia del JSON crudo (content, stop_reason, usage) y refutación a Mateo.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos ([DONE] y líneas `: keep-alive`, timeout default 5s de httpx y pooling, 200 OK con stop_reason="max_tokens" vs 400).
- Escena 5 (2 min): Quiz relámpago en pantalla y puente directo a week_00c_stack_warmup/w00_07_httpx_async_client/starter.py .. w00_09_raw_llm_http_call/starter.py.
```
