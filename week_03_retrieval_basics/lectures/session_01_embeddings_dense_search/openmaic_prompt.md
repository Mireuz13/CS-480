# Configuración Lista para OpenMAIC — Semana 3 · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica el Paper 02 fundacional de RAG (Lewis et al., 2020) contrastando memoria paramétrica (seq2seq BART) vs. no paramétrica (índice DPR/MIPS), RAG-Sequence vs. RAG-Token, hot-swapping del índice sin reentrenar pesos (70%/68% vs. 12%/4%), por qué RAG-BM25 gana en FEVER entity-centric y cuándo ocurre retriever collapse; luego traza en pizarra similitud coseno vs. dot product con normalización L2, Top-K denso y masked mean_pooling con attention_mask en Hugging Face.
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 desafía al profesor proponiendo usar last_hidden_state.mean(dim=1) directo porque supone que <pad> vale cero, y usar dot(q, d) sin normalizar L2 porque cree que preserva el mismo ranking, forzando la demostración numérica en pizarra de contaminación por batch padding y de cómo un vector largo con 45° de error vence a uno corto perfectamente alineado.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (alucinación por memoria paramétrica congelada, documentos largos robando Top-1 sin norma L2, batch padding contaminando .mean(dim=1) y NaN por vector nulo).
- Escena 2 (6 min): Diagrama Mermaid y analogía del Paper 02 RAG (memoria paramétrica vs. no paramétrica, RAG-Sequence vs. RAG-Token, hot-swapping 70%/68% vs. 12%/4%, FEVER BM25 y retriever collapse).
- Escena 3 (6 min): Traza paso a paso en pizarra de masked mean_pooling con attention_mask, normalización L2 (dot == cosine) y debate con Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (<pad> y máscara todo ceros en mean_pooling, norma cero/NaN en coseno y Top-K, k fuera de rango e índice desfasado/colapso en RAG).
- Escena 5 (2 min): Quiz relámpago en pantalla y llamado a abrir week_03_retrieval_basics/ps_004_calculate_embedding_similarity/starter.py, ps_005_top_k_semantic_search/starter.py y ps_006_generate_hf_embeddings/starter.py.
```
