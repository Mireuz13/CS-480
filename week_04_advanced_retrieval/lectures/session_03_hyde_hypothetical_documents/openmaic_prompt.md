# Configuración Lista para OpenMAIC — Semana 4 · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica por qué una pregunta corta vive en una región distinta del espacio vectorial que una respuesta técnica declarativa, traza la arquitectura de HyDE (Hypothetical Document Embeddings) desde la generación del pasaje hipotético hasta el promediado ponderado + re-normalización L2 con el embedding de la query original, y advierte sobre el peligro real de alucinación de entidades raras o códigos propietarios.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 pregunta por qué no devolverle directo al usuario el documento hipotético generado por el LLM en vez de buscar en el índice vectorial, y cuestiona si las alucinaciones del LLM no terminan arruinando siempre el vector de búsqueda. Fuerza al profesor a distinguir entre alineación estilística vs. verdad factual y demostrar matemáticamente el rol del ancla `emb(query)`.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (asimetría pregunta-respuesta en códigos/diagnósticos como `exit code 137 -> OOMKilled` y desvío vectorial cuando HyDE alucina sobre un flag propietario `--x-nova-grace`).
- Escena 2 (6 min): Diagrama Mermaid de HyDE + analogía del retrato hablado (*identikit*) policial y fórmula del centroide normalizado L2 entre `e(q)` y `e(h_1..h_M)`.
- Escena 3 (6 min): Traza numérica en pizarra comparando caso exitoso vs. caso con alucinación de entidad rara y debate completo con Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (alucinación de entidades raras sin ancla, olvidar re-normalizar L2 o documento hipotético vacío, y fuga del documento sintético hacia los resultados devueltos al usuario).
- Escena 5 (2 min): Quiz relámpago numérico en 2D con vectores ortogonales y puente directo a `week_04_advanced_retrieval/ps_117_hyde_hypothetical_doc_search/starter.py`.
```
