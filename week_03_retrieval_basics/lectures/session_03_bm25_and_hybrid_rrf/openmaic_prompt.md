# Configuración Lista para OpenMAIC — Semana 3 · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica por qué el Paper 02 (RAG) mostró que BM25 vence al retriever denso en FEVER (claims centrados en entidades), desglosa la fórmula exacta de BM25 con saturación TF `(k1 + 1) * tf / (tf + k1 * (1 - b + b * dl / avgdl))` e IDF estable `ln(1 + (N - df + 0.5) / (df + 0.5))`, y demuestra por qué Reciprocal Rank Fusion `1 / (k + rank)` supera a sumar scores crudos o usar min-max sin calibración.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 cuestiona al profesor diciendo que un término repetido 50 veces debería valer 50 veces más (sin saturación `k1`) y que para combinar BM25 con similitud coseno basta normalizar min-max o hacer una suma ponderada `0.5 * bm25 + 0.5 * cosine`, forzando la traza numérica en pizarra de saturación TF, outliers que aplastan min-max y consenso ordinal RRF.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (búsqueda densa confundiendo IDs/códigos exactos, logs largos secuestrando TF lineal y scores BM25 aplastando al coseno al sumarlos crudos).
- Escena 2 (6 min): Diagrama Mermaid de doble rama léxica/densa + analogía de dos jueces con escalas incompatibles decidiendo por medallas de posición (RRF) y ecuaciones de BM25/IDF.
- Escena 3 (6 min): Traza numérica en pizarra de saturación TF (tf=1, 5, 100 -> techo k1+1), comparación suma cruda vs. RRF (k=60) y refutación a Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (IDF negativo cuando df > N/2 o división por avgdl=0, presencia parcial y rank 1-based en RRF, y duplicados o empates en rankings).
- Escena 5 (2 min): Quiz relámpago en pantalla y puente directo a week_03_retrieval_basics/ps_040_build_bm25_from_scratch/starter.py y ps_047_fuse_bm25_dense_rrf/starter.py.
```
