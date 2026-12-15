# Configuración Lista para OpenMAIC — Semana 1 · Sesión 4

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en pizarra cómo decodificar bytes UTF-8 de red sin corromper caracteres multibyte usando un IncrementalDecoder, ensamblar deltas SSE multi-chunk incluyendo tool_calls paralelos fragmentados por index (sin pisar id/name cuando llegan None), cerrar provisionalmente JSON parcial mediante una máquina de estados léxica (pila LIFO de llaves/corchetes + control de strings y escapes), y unir toda la Semana 1 en la arquitectura de MP1: ModelClient.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 desafía al profesor proponiendo concatenar tool_calls siempre en tool_calls[-1] y cerrar JSON parcial contando llaves para pegar "}" al final, forzando la traza en pizarra de deltas intercalados (index 0, 1, 0) y de un string parcial terminado en backslash ("\").

Estructura estricta:
- Escena 1 (2 min): Los 4 fallos en vivo de streaming (UTF-8 partido, tool_calls[-1] mezclado, UI congelada o auto-cierre ingenuo roto, IndexError en chunk final solo con usage).
- Escena 2 (6 min): Diagrama Mermaid del pipeline streaming y arquitectura unificada de MP1: ModelClient con analogía del subtitulador en vivo + constructor con andamios temporales.
- Escena 3 (6 min): Traza paso a paso de tool_calls indexados, máquina de estados de auto-cierre JSON y debate con Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (UTF-8 multibyte dividido entre chunks, coma/clave/escape colgante en JSON parcial, chunk final choices=[] con usage y finish_reason="length" en MP1).
- Escena 5 (2 min): Reto relámpago en pantalla y llamado a abrir week_01_model_apis/ps_065_assemble_stream_reply/starter.py, ps_036_parse_stream_json/starter.py y mp01_model_client/starter.py.
```
