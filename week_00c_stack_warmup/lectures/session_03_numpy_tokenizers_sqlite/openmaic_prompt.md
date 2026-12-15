# Configuración Lista para OpenMAIC — Módulo 0C (`week_00c_stack_warmup`) · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica con trazas en pizarra cómo calcular similitud coseno vectorizada en NumPy sin bucles for protegiendo divisiones por cero (norma=0), cómo funciona el round-trip en Hugging Face AutoTokenizer con las sutilezas BPE de espacios iniciales y tokens especiales, y cómo persistir historial en sqlite3 con transacciones, executemany, consultas parametrizadas (?) anti-SQL-injection y recuperación de los últimos N turnos en orden cronológico.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 cuestiona al profesor diciendo que un bucle for sobre 100 vectores basta, que nan_to_num arregla cualquier división por cero después, y que ORDER BY created_at DESC LIMIT 5 ya devuelve bien el historial de chat, forzando la demostración del bug de np.argmax con NaN y de mensajes entregados al revés al LLM.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción a las 3 AM (NaN ganando argmax, cálculos rotos por BPE/espacio inicial, SQL Injection y turnos invertidos).
- Escena 2 (6 min): Diagrama Mermaid y analogía del archivista en 3 estaciones (prensa NumPy, troqueladora BPE, bóveda atómica SQLite).
- Escena 3 (6 min): Traza paso a paso en pizarra (np.divide con where, encode/decode con y sin espacio inicial, subconsulta DESC LIMIT ? + ORDER ASC) y refutación a Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (norma cero y NaN, flags add_special_tokens/clean_up_tokenization_spaces en BPE, placeholders ? + transacciones with conn + desempate por id).
- Escena 5 (2 min): Quiz relámpago en pantalla y puente directo a week_00c_stack_warmup/w00_10_cosine_similarity_numpy/starter.py .. w00_12_sqlite_chat_history/starter.py.
```
