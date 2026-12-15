# Configuración Lista para OpenMAIC — Semana 5 · Sesión 4

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica cómo auditar un sistema RAG en producción sin respuestas doradas (`y_gold`) mediante la Tríada RAG libre de referencia (`ps_126`), mapeando cada arista al marco de Paper 03 (Self-RAG): Context Relevance (`ISREL`), Groundedness/Faithfulness (`ISSUP`, siguiendo la regla estricta de Tabla 11 de no usar conocimiento externo del juez) y Answer Relevance (`ISUSE`, Tabla 12). Cierra conectando toda la Semana 5 con el proyecto integrador `mp04a_grounded_rag_system` (26 pasos: chunking, búsqueda híbrida, resolución de conflictos, citas verificables por oración y abstención).
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 objeta que si la respuesta es cierta en el mundo real (ej. Redis en puerto 6379 aunque el contexto hable de PostgreSQL) no debería recibir Groundedness=0.0, y propone resumir los 3 ejes con un simple promedio aritmético `(CR + GR + AR) / 3`. El profesor demuestra por qué las fugas paramétricas rompen la seguridad y cómo la media aritmética aprueba alucinaciones peligrosas.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción sin respuesta de referencia y por qué cada eje aislado engaña (alucinación elocuente, loro evasivo, retriever bueno con generador infiel).
- Escena 2 (6 min): Diagrama Mermaid de la Tríada RAG + arquitectura completa de `mp04a_grounded_rag_system` y analogía del tribunal de 3 peritos.
- Escena 3 (6 min): Traza comparativa en pizarra de 3 firmas de Tríada (sano, fuga paramétrica, fiel pero inútil) + debate con Mateo sobre verdad externa y veto en la agregación.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (no castigar la abstención calibrada, descomposición atómica oración-por-oración en Groundedness, y detectar contexto inflado con 9 distractores).
- Escena 5 (2 min): Quiz relámpago en pantalla y llamado a abrir week_05_rag_grounding/ps_126_reference_free_rag_judge/starter.py y week_05_rag_grounding/mp04a_grounded_rag_system/starter.py.
```
