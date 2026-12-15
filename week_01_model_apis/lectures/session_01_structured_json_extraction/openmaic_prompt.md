# Configuración Lista para OpenMAIC — Semana 1 · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica con ejemplos reales de fallos a las 3 AM en producción, dibuja en la pizarra la frontera probabilística vs. determinista y traza `JSONDecoder.raw_decode` paso a paso.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 desafía al profesor proponiendo usar una expresión regular `r"\{.*\}"` o un contador manual de llaves `{` y `}`, forzando la demostración en pizarra con llaves dentro de strings JSON.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción con `json.loads(reply)` directo.
- Escena 2 (6 min): Embudo de 4 capas (`strip <think>` -> `markdown fences` -> `raw_decode` -> `schema`).
- Escena 3 (6 min): Duelo en pizarra Regex vs. Contador de llaves vs. `raw_decode`.
- Escena 4 (4 min): Los 3 casos borde letales (`<think>` truncado sin cierre, primitivos numéricos en prosa y múltiples bloques Markdown).
- Escena 5 (2 min): Quiz interactivo relámpago y llamado a abrir `week_01_model_apis/ps_001_parse_model_json/starter.py` en VS Code o Antigravity.
```
