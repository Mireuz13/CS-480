# Configuración Lista para OpenMAIC — Semana 4 · Sesión 4

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica la arquitectura de interacción tardía (Late Interaction) de ColBERT frente a Bi-Encoders y Cross-Encoders, desglosa las matrices de embeddings por token `(L_q, d)` y `(L_d, d)` junto al operador `MaxSim = sum_i max_j cos(q_i, d_j)`, analiza el trade-off de memoria vs. precisión/latencia, y conecta toda la Semana 4 con el proyecto integrador `mp03_part2_reranking_benchmark`.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 desafía al profesor cuestionando si almacenar `128` vectores por documento no hace explotar la RAM `128x` frente a un Bi-Encoder, y propone usar `mean_j` en lugar de `max_j` dentro de `MaxSim` para considerar todo el párrafo. Fuerza al profesor a demostrar cómo `mean_j` reintroduce la dilución de señal, por qué sumar sobre `j` sesga a favor de documentos largos, y cómo se comprime la memoria (proyección `d=128` + cuantización o uso en Etapa 2).

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (un documento largo multi-tema diluyendo un parámetro exacto bajo 1 vector `[CLS]`/mean-pool, vs. el costo online de Cross-Encoder).
- Escena 2 (6 min): Diagrama Mermaid del flujo `Q (L_q, d) @ D^T (d, L_d) -> max sobre j -> sum sobre i`, analogía de lista de compras por pasillo y puente directo hacia `mp03_part2_reranking_benchmark`.
- Escena 3 (6 min): Traza matricial en pizarra (`2x3`), comparativa numérica de memoria (`3 GB` vs `384 GB` vs `4 GB` proyectado/cuantizado) y refutación a Mateo.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (ejes invertidos o `mean_j` en vez de `max_j`, tokens `<pad>` / vectores sin normalizar L2, y matrices vacías `L_q == 0` o `L_d == 0`).
- Escena 5 (2 min): Quiz relámpago calculando `MaxSim` sobre dos matrices `2x3` y puente directo a `week_04_advanced_retrieval/ps_122_colbert_late_interaction/starter.py` y `mp03_part2_reranking_benchmark/starter.py`.
```
