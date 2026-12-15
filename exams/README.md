# Evaluaciones Quincenales CS-480 (9 Sprints de Diagnóstico)

Cada prueba dura **45 minutos** divididos en **3 estaciones de 15 minutos** centradas en razonar, diagnosticar y operar código sin boilerplate:

1. **Estación 1 (`station_1_bug_autopsy.md`):** Autopsia de un bug silencioso (20–40 líneas que corren sin lanzar excepción pero producen resultados erróneos).
2. **Estación 2 (`station_2_tradeoffs.md`):** Decisión de arquitectura y *trade-offs* bajo restricciones reales de latencia, costo o seguridad.
3. **Estación 3 (`station_3_code_surgery/`):** Cirugía de código focalizada (1 función crítica de 15–25 líneas con suite `pytest` lista).

| Prueba | Carpeta | Al cierre de... | Foco de razonamiento |
| :--- | :--- | :--- | :--- |
| **Prueba Quincenal 1** | [`exam_01_python_dsa`](./exam_01_python_dsa/) | Módulos 0A + 0B | Fluidez en Python idiomático y elección de estructuras de datos / complejidad. |
| **Prueba Quincenal 2** | [`exam_02_apis_streaming`](./exam_02_apis_streaming/) | Módulo 0C + Semana 1 | Resiliencia de APIs, streaming, retries y validación estricta. |
| **Prueba Quincenal 3** | [`exam_03_context_retrieval`](./exam_03_context_retrieval/) | Semanas 2 + 3 | Presupuesto de contexto, prompt caching y métricas de recuperación (BM25 + RRF). |
| **Prueba Quincenal 4** | [`exam_04_rag_grounding`](./exam_04_rag_grounding/) | Semanas 4 + 5 | Diagnóstico de RAG roto, alucinaciones, citas y abstención (no-answer). |
| **Prueba Quincenal 5** | [`exam_05_agentic_rag_tools`](./exam_05_agentic_rag_tools/) | Semanas 6 + 7 | RAG agéntico, contratos JSON Schema e idempotencia en tool calling. |
| **Prueba Quincenal 6** | [`exam_06_loops_concurrency`](./exam_06_loops_concurrency/) | Semanas 8 + 9 | Concurrencia segura, control de bucles agénticos y límites de presupuesto. |
| **Prueba Quincenal 7** | [`exam_07_coding_multiagent`](./exam_07_coding_multiagent/) | Semanas 10 + 11 | Patrones de razonamiento, Ralph loops, edición de código y multi-agente. |
| **Prueba Quincenal 8** | [`exam_08_mcp_evals`](./exam_08_mcp_evals/) | Semanas 12 + 13 | Protocolo MCP, sandboxing, diseño de evals y primera divergencia en trazas. |
| **Prueba Quincenal 9** | [`exam_09_prod_posttraining`](./exam_09_prod_posttraining/) | Semanas 14 a 18 | Seguridad (trifecta letal), arquitectura distribuida, LoRA/GRPO y weight-space. |
