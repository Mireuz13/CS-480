# MP-08 · Multi-Agent Cited Research Agent (`mp08_cited_research_agent`)

> **Proyecto semanal:** Orquestador de investigación multi-agente con citas verificadas (26 pasos · ~3 horas · Verificación 100% offline).

## Arquitectura del Sistema
Construye un sistema multi-agente de producción combinando las piezas de Semana 11:
1. **Descomposición y Prioridad (`SubQuestion`):** divide una consulta amplia en subpreguntas priorizadas con costo estimado.
2. **Fan-Out con Reserva de Presupuesto (`BudgetLedger`) y Concurrencia Acotada (`asyncio.Semaphore`):** nunca rebasa `total_token_budget`, omite subtareas de menor prioridad si el saldo es insuficiente y aísla excepciones/timeouts individuales por subagente sin derrumbar la corrida (`degraded` vs `complete`).
3. **Scratchpad Compartido Seguro (`ResearchScratchpad`):** almacena `SourceDocument`s recuperados y `FindingClaim`s con control de concurrencia sin *lost updates*.
4. **Gate Estándar de Citas (`verify_citations`, `synthesize_cited_report`):** valida que toda oración o hallazgo cite `[doc_id]`s que **realmente existen** en los documentos recuperados y que respalden léxicamente la afirmación (rechaza citas inventadas `[doc_fake]` o afirmaciones no soportadas).
5. **Resumen con Cobertura Honesta:** lista qué subpreguntas quedaron cubiertas, cuáles fallaron u omitieron por presupuesto y todas las fuentes únicas utilizadas.
