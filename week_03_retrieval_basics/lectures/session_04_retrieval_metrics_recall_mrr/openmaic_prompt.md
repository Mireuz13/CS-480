# Configuración Lista para OpenMAIC — Semana 3 · Sesión 4

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica cómo evaluar científicamente un sistema de recuperación usando Recall@k (cobertura) y MRR / Mean Reciprocal Rank (posición del primer documento relevante), demostrando con casos numéricos cuándo una métrica engaña sin la otra (ej. Recall@10=1.0 con MRR=0.20 o MRR=1.0 con Recall@5=0.25) y conectando directamente la tubería completa de la Semana 3 (Chunking + Provenance + BM25 + Dense + RRF) con el proyecto integrador mp03_part1_hybrid_catalog_search.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 cuestiona la necesidad de medir MRR cuando Recall@5 ya es 1.0 (argumentando que el LLM leerá todo el Top-5 igual) y propone asignar Recall=1.0 si una query viene sin documentos relevantes en los qrels, forzando al profesor a conectar con Lost in the Middle (Paper 01), la ponderación por retriever en RAG (Paper 02) y el peligro de NaN/falsos positivos.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (desplegar cambios por intuición, Recall@10=1.0 con evidencia enterrada en puesto #9/#10, MRR=1.0 con respuestas incompletas y duplicados inflando scores).
- Escena 2 (6 min): Diagrama Mermaid integrando toda la Semana 3 hacia mp03_part1_hybrid_catalog_search + analogía del camión de rescate (Recall@k) vs. sala de triaje (MRR) y fórmulas exactas.
- Escena 3 (6 min): Traza comparativa de Retriever Alfa vs. Retriever Beta en pizarra + refutación a Mateo sobre orden de contexto, recortes futuros de k y consultas con relevant vacío.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (duplicados inflando Recall > 1.0, sumar múltiples aciertos en RR o dividir por 0 en relevant vacío, y mapeo chunk -> doc_id en mp03_part1).
- Escena 5 (2 min): Quiz relámpago en pantalla y puente directo a week_03_retrieval_basics/ps_024_measure_recall_and_mrr/starter.py y mp03_part1_hybrid_catalog_search/starter.py.
```
