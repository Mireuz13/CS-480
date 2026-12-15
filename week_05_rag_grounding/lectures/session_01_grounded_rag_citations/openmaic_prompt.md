# Configuración Lista para OpenMAIC — Semana 5 · Sesión 1

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica el pipeline RAG de extremo a extremo basado en el Paper 02 (Lewis et al., 2020: memoria no paramétrica DPR/MIPS + memoria paramétrica BART, RAG-Sequence vs. RAG-Token, e ejemplo Hemingway Fig. 2), destacando por qué RAG clásico marginaliza documentos latentes sin emitir citas explícitas y por qué la salida debe llevar citas [doc_id] por segmento verificadas oración por oración (tanto existencia en Top-K como entailment real).
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 desafía al profesor proponiendo evitar la verificación oración por oración y simplemente validar con un regex que al final del párrafo exista al menos un [doc_id] presente en el Top-K, forzando al profesor a demostrar en pizarra el "contrabando de afirmaciones" y el fallo "Plausible but not supported" de la Tabla 6 de Self-RAG (Paper 03).

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (citas fantasma [doc_7], contrabando de oraciones desde pesos paramétricos sin cita y citas cosméticas de IDs reales que dicen otra cosa).
- Escena 2 (6 min): Diagrama Mermaid del pipeline RAG con citas y analogía del periodista con expediente sellado (conectando Paper 02 RAG-Sequence/Token con verificación explícita por segmento).
- Escena 3 (6 min): Traza paso a paso de 3 oraciones frente a retrieved_ids en pizarra + refutación a Sofía sobre verificación global vs. oración por oración y entailment.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (citas agrupadas o fantasma, segmentación rota por abreviaturas/versiones v1.2 y frases de abstención, y oraciones multi-documento [doc_1][doc_2]).
- Escena 5 (2 min): Quiz relámpago en pantalla y llamado a abrir week_05_rag_grounding/ps_008_build_first_rag_pipeline/starter.py, ps_053_answer_with_citations_or_abstain/starter.py y ps_074_verify_sentence_citations/starter.py.
```
