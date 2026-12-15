# Configuración Lista para OpenMAIC — Semana 4 · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica la diferencia arquitectónica entre un Bi-Encoder (`O(1)` online por vector precomputado, pero con cuello de botella de información) y un Cross-Encoder (`O(K)` pares `[CLS] query [SEP] doc [SEP]` con atención cruzada token-a-token), diseñando en pizarra el embudo estándar de producción `Retrieve Top-100 -> Rerank Top-5` sujeto a presupuesto estricto de latencia (SLA).
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 cuestiona por qué no basta subir la dimensión del Bi-Encoder a `4096` para evitar el Cross-Encoder, y propone pasar `Top-2000` candidatos al reranker para alcanzar 100% de Recall. Fuerza al profesor a demostrar el aislamiento de tokens en Bi-Encoders y la curva de latencia/Pareto de `K`.

Estructura estricta:
- Escena 1 (2 min): Qué explota en producción (Bi-Encoder ignorando negaciones como "NO cobran comisión", Cross-Encoder sobre 1M docs tardando 25 min, y cómo el embudo 2-etapas resuelve ambos).
- Escena 2 (6 min): Diagrama Mermaid de `Etapa 1 ANN O(1) -> Top-100 -> Etapa 2 Cross-Encoder O(K) -> Top-5` y analogía de catálogo rápido vs. entrevista técnica cara a cara.
- Escena 3 (6 min): Tabla comparativa de latencias en pizarra + ejemplo de atención cruzada sobre negación (`"sin tarifa"` vs `"cobra 5%"`) y refutación a Mateo.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (techo duro de Recall en Etapa 1 vs presupuesto de latencia, truncamiento `only_second` protegiendo la query en `512` tokens, y manejo de logits crudos sin calibrar o candidatos vacíos).
- Escena 5 (2 min): Quiz relámpago numérico de presupuesto de latencia/Recall y puente directo a `week_04_advanced_retrieval/ps_037_rerank_retrieved_chunks/starter.py` y `ps_073_cross_encoder_reranking/starter.py`.
```
