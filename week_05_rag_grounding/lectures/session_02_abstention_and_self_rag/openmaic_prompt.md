# Configuración Lista para OpenMAIC — Semana 5 · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en profundidad el Paper 03 (Self-RAG: Asai et al., 2023), detallando por qué recuperar indiscriminadamente daña la versatilidad y la calidad (caída en PopQA de 43.6 a 24.7 con Retrieve top 1 en Tabla 3a), los cuatro tokens de reflexión exactos (`Retrieve {yes, no, continue}`, `ISREL {relevant, irrelevant}`, `ISSUP {fully supported, partially supported, no support}`, `ISUSE {5..1}`), el umbral adaptativo p(Yes)/(p(Yes)+p(No)) > delta, el tree-decoding con pesos w_G y cómo implementar gating adaptativo (`ps_080`) más abstención calibrada (`ps_026`) cuando ISREL == irrelevant o ISSUP == no support.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 cuestiona la abstención cuando ISREL == irrelevant argumentando que el LLM debería responder desde su conocimiento paramétrico preentrenado, y propone subir delta a 0.85 para ahorrar llamadas al retriever, forzando al profesor a demostrar los datos de fuga paramétrica (18%–20% en Llama2-chat/Alpaca vs. 2% en Self-RAG) y el colapso de precisión en PopQA (Fig. 3c).

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción con Always-Retrieve + Never-Abstain (ruido en tareas creativas, entidad adyacente errónea como Senado vs. Cámara de Representantes, y alucinación paramétrica ante falta de soporte).
- Escena 2 (6 min): Diagrama Mermaid completo de Self-RAG, los 4 tokens de reflexión, fórmula de tree-decoding y thresholding adaptativo (delta).
- Escena 3 (6 min): Traza de 3 consultas en pizarra (matemática pura, hecho verificado y abstención por ISREL=irrelevant) + refutación a Mateo.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (confundir Retrieve=no con abstención, trampa de entidad adyacente en ISREL de Tabla 10, y medias verdades partially supported en Tabla 6).
- Escena 5 (2 min): Quiz relámpago en pantalla y llamado a abrir week_05_rag_grounding/ps_080_adaptive_retrieval_gating/starter.py y ps_026_admit_unknown_abstention/starter.py.
```
