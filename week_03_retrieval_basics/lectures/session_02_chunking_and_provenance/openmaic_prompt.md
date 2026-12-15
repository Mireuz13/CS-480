# Configuración Lista para OpenMAIC — Semana 3 · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en pizarra cómo diseñar un chunker consciente de fronteras (oraciones, párrafos, bloques de código) con solapamiento (overlap) seguro, y cómo adjuntar metadatos de Provenance (doc_id, chunk_index, char_start, char_end, section) garantizando el invariante raw_doc[char_start:char_end] == chunk.text para citas y auditoría RAG.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 cuestiona la necesidad de tracking de offsets y fronteras, proponiendo cortar con `' '.join(text.split()[i:i+100])` y reconstruir posiciones después con `text.find(chunk)`, forzando al profesor a demostrar en pizarra cómo `.split()` destruye código/saltos de línea y cómo `.find()` falla ante párrafos repetidos asignando la sección equivocada.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (palabras partidas invirtiendo cláusulas, funciones de código cortadas, huecos sin overlap y citas imposibles de verificar).
- Escena 2 (6 min): Diagrama Mermaid y analogía del encuadernador forense con coordenadas GPS (fronteras seguras + overlap + sobre de Provenance).
- Escena 3 (6 min): Traza paso a paso de cursor con offsets reales y sección activa + refutación a Mateo sobre `.split()` y `.find()`.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (overlap >= chunk_size causando bucle infinito, tokens/URLs/bloques más largos que chunk_size, y offsets rotos por .strip()/.find()).
- Escena 5 (2 min): Quiz relámpago en pantalla y puente directo a week_03_retrieval_basics/ps_007_build_document_chunker/starter.py y ps_112_chunk_provenance_metadata/starter.py.
```
