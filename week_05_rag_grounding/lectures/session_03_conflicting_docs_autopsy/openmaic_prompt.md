# Configuración Lista para OpenMAIC — Semana 5 · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica cómo resolver documentos contradictorios sin promediar mentiras (`ps_079`: jerarquía Autoridad -> Timestamp/Vigencia -> Reporte transparente del conflicto citando ambas fuentes, conectando con Paper 02 §4.5 hot-swapping temporal y Paper 03 Tabla 7 `ISSUP=Contradictory`) y guía una autopsia sistemática en 5 estaciones para depurar un sistema RAG roto en PyTorch (`ps_009`: chunking sin overlap, embedding mismatch / model.train() / attention_mask, post-filtering tras top_k, vector sin normalizar L2, y top-k perdido en el medio).
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 propone dos atajos peligrosos: resolver empates entre 14 y 30 días promediando (~22 días) o eligiendo el documento de mayor similitud coseno, y mezclar dos encoders distintos en PyTorch asumiendo compatibilidad porque ambos tienen dimensión 768. El profesor refuta ambos puntos numérica y conceptualmente en pizarra.

Estructura estricta:
- Escena 1 (2 min): Fallos silenciosos en producción (promedios inventados ante políticas contradictorias y un pipeline PyTorch que corre sin excepciones pero devuelve [] o basura).
- Escena 2 (6 min): Diagrama Mermaid doble (árbol de decisión Autoridad/Timestamp/Reporte en ps_079 + autopsia en 5 estaciones de ps_009) y analogía del juez histórico y el osciloscopio forense.
- Escena 3 (6 min): Traza en pizarra de un conflicto a 3 documentos (blog nuevo vs. políticas oficiales de distintas fechas) + traza de post-filtering vaciando resultados + debate con Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (preguntas históricas y timestamp=None, post-filtering + Lost in the Middle, y model.train()/dropout + falta de overlap + norma L2).
- Escena 5 (2 min): Quiz relámpago diagnóstico y llamado a abrir week_05_rag_grounding/ps_079_resolve_conflicting_documents/starter.py y ps_009_fix_broken_rag_system/starter.py.
```
