# Configuración Lista para OpenMAIC — Semana 2 · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en pizarra la gestión de ventana de contexto inspirada en sistemas operativos (MemGPT: Main Context RAM vs External Storage), demostrando cómo recortar conversaciones manteniendo intacto el system_prompt y agrupando bloques atómicos [assistant(tool_calls) + tool(results)] para evitar resultados huérfanos, cómo calcular presupuestos estrictos descontando max_output_tokens y framing overhead, y cómo compactar historial antiguo en memoria estructurada de decisiones, restricciones y hechos clave.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 desafía al profesor proponiendo borrar el mensaje assistant(tool_calls) dejando únicamente el role="tool" útil para ahorrar tokens, y resumir toda la conversación en una sola frase libre cada 5 turnos, forzando la demostración en pizarra del error HTTP 400 por tool_call_id huérfano y la pérdida silenciosa de decisiones numéricas en resúmenes iterativos sin estructura.

Estructura estricta:
- Escena 1 (2 min): Los 4 desastres en sesiones largas (amputar system_prompt, tool huérfano HTTP 400, context_length_exceeded por olvidar max_output_tokens y amnesia de decisiones tras resumir).
- Escena 2 (6 min): Diagrama Mermaid del flujo de presupuesto neto, unidades atómicas y compactación con analogía de RAM/disco de MemGPT.
- Escena 3 (6 min): Traza comparativa de corte ciego vs corte por grupos atómicos, cálculo de techo neto de tokens, esquema de memoria de decisiones y debate con Mateo.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (múltiples tool_calls en un turno, presupuesto imposible o conteo sin overhead, y compactación que preserva cola reciente fusionando memoria previa sin duplicar).
- Escena 5 (2 min): Reto relámpago numérico en pantalla y llamado a abrir week_02_context_engineering/ps_039_trim_conversation_keep_system/starter.py, ps_035_stay_under_token_budget/starter.py y ps_069_compact_long_conversation/starter.py.
```
