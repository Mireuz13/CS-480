# Configuración Lista para OpenMAIC — Semana 2 · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica con cifras empíricas reales del Paper 01 ("Lost in the Middle: How Language Models Use Long Contexts", Liu et al., 2023) por qué la exactitud dibuja una curva en U (primacy + recency bias): GPT-3.5-Turbo con 20 documentos cae de 75.8% en Index 0 a 53.8% en Index 9 (peor que closed-book 56.1%) y sube a 63.2% en Index 19, mientras GPT-3.5-16K y Claude-1.3-100K muestran exactamente la misma caída; y demuestra cómo mitigarlo seleccionando dinámicamente ejemplos few-shot por similitud y presupuesto (ps_068), truncando k antes de la saturación y reordenando extremos [1, 3, ..., 4, 2] (ps_070).
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 cuestiona por qué la autoatención cuadrática de un Transformer sufre este sesgo en modelos de 16K/100K y propone simplemente usar query-aware contextualization (repetir la pregunta antes y después de los documentos), forzando al profesor a explicar en pizarra la diferencia entre key-value retrieval sintético (donde sí ayuda) y multi-document QA real (Figura 9 del paper, donde persiste la curva en U).

Estructura estricta:
- Escena 1 (2 min): El mito de los 100K tokens vs las cifras reales del Paper 01 (75.8% -> 53.8% -> 63.2% frente a 56.1% closed-book, más modelos extended-context 16K/100K).
- Escena 2 (6 min): Diagrama Mermaid del pipeline few-shot dinámico + truncar k + reordenamiento a extremos y analogía del serial-position effect (primacy + recency) junto a la saturación en k=20 vs 50 (~1.5% / ~1%).
- Escena 3 (6 min): Traza en pizarra de selección few-shot con budget, algoritmo zigzag [1, 3, ..., 4, 2] sobre [d1..d6] y debate con Sofía sobre Transformer causal, Llama-2 7B/13B/70B y query-aware contextualization.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (n=0..3 al reordenar, saltar ejemplos gigantes que exceden el budget sin hacer break prematuro, y evitar que evidencia clave caiga al centro muerto).
- Escena 5 (2 min): Reto relámpago con datos del Paper 01 y llamado a abrir week_02_context_engineering/ps_068_select_dynamic_few_shot/starter.py y ps_070_position_context_lost_in_middle/starter.py.
```
