# Configuración Lista para OpenMAIC — Semana 2 · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en pizarra por qué las APIs LLM son stateless, cómo evitar fugas y aliasing de estado conversacional entre sesiones mediante copias defensivas, cómo reparar JSON inválido usando reprompting dirigido con el error exacto de parsing o Pydantic, y cómo continuar respuestas cortadas por finish_reason="length" cosiendo solapamientos sufijo-prefijo sin partir ni duplicar palabras.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 cuestiona al profesor argumentando que reintentar el prompt original con temperature=0.7 ahorra tokens frente al reprompting dirigido con el error exacto, y que unir fragmentos truncados con un espacio (' '.join) es suficiente, forzando la demostración en pizarra con errores deterministas de tipo en Pydantic y cortes a mitad de palabra o clave JSON.

Estructura estricta:
- Escena 1 (2 min): Los 3 fallos de producción (fuga de estado por argumento/atributo mutable compartido, bucle ciego sobre JSON inválido y texto corrompido al ignorar o unir mal finish_reason="length").
- Escena 2 (6 min): Diagrama Mermaid del ciclo de aislamiento de sesión, continuación por truncamiento y reparación dirigida, con analogía de expediente sellado + lápiz rojo + cinta empalmada.
- Escena 3 (6 min): Traza paso a paso de aliasing en memoria, reprompt con ValidationError exacto, empalme longest suffix-prefix overlap y debate con Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (aliasing de listas externas o por defecto mutables, contaminación de historial o falta de límite max_repairs, y progreso vacío o bucle infinito en continuaciones).
- Escena 5 (2 min): Reto relámpago en pantalla y llamado a abrir week_02_context_engineering/ps_061_carry_conversation_state/starter.py, ps_062_reprompt_invalid_json/starter.py y ps_063_continue_truncated_reply/starter.py.
```
