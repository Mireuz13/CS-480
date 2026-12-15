# Configuración Lista para OpenMAIC — Semana 4 · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica cuándo la búsqueda semántica supera a la léxica y cuándo los códigos exactos requieren matching léxico (`ps_072`), muestra cómo el Query Rewriting (`ps_075`) cierra la brecha entre la jerga del usuario y el vocabulario del corpus preservando entidades clave, y demuestra en pizarra el bug fatal de Post-Filtering frente al Pre-Filtering por metadatos (`ps_076`).
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 desafía al profesor proponiendo dos atajos comunes: primero, pedir Top-20 global y post-filtrar en Python en lugar de pre-filtrar antes del ranking; segundo, expandir cada palabra de la query con 15 sinónimos para maximizar Recall. Fuerza al profesor a demostrar el colapso de resultados (*starvation*) en filtros selectivos y el *query drift* por sobre-expansión.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (paráfrasis vs. códigos literales, queries coloquiales desconectadas del corpus, y Post-Filtering devolviendo `[]` aunque existen decenas de documentos válidos).
- Escena 2 (6 min): Diagrama Mermaid del pipeline `Query Rewriter + Pre-Filter -> Scorer Semántico/Léxico -> Top-K` y analogía de traductor + archivo etiquetado.
- Escena 3 (6 min): Traza paso a paso en pizarra de 6 documentos con `category == "billing"` (`k=2`) comparando Post-Filtering (`[]`) vs. Pre-Filtering (`[d4, d5]`) y debate con Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (filtros altamente selectivos, Query Rewriter protegiendo códigos/versiones literales, y manejo seguro de filtros vacíos o sin coincidencias sin hacer fallback inseguro).
- Escena 5 (2 min): Quiz relámpago en pantalla y puente directo a `week_04_advanced_retrieval/ps_072_semantic_vs_lexical_search/starter.py`, `ps_075_rewrite_query_before_search/starter.py` y `ps_076_metadata_pre_filtering/starter.py`.
```
