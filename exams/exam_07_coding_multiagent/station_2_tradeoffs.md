# Estación 2 — Decisiones de Arquitectura y Trade-offs (15 min)

## Escenario de Producción
Debes diseñar el sistema autónomo de ingeniería de tu empresa para **dos flujos distintos**:
- **Flujo A (Bug Repair CI Bot):** Resuelve issues bien acotados con suite `pytest` ya existente (`25` tickets/día; restricción dura de **precisión verificada** y `< $0.40/issue`).
- **Flujo B (Forensic Deep-Research Agent):** Investiga incidentes de producción consultando 8 repositorios/documentos internos con presupuesto fijo de **$0.50 por investigación** y requisito de **cero citas inventadas**.

## Preguntas de Arquitectura
1. **Self-Consistency vs Batching vs Pi/Ralph Loop (Flujo A):**
   - El VP sugiere lanzar *Self-Consistency* ($5\times$ llamadas CoT completas por cada patch de código) **sin normalizar respuestas**. Evalúa por qué falla en patches de código vs cálculos numéricos (cita evidencia de Wang et al. respecto a cuándo ayuda Self-Consistency y cuándo es mejor `Ralph Loop` con verificación `pytest`).
2. **Estrategia de Handoff & Contexto (Flujo B):**
   - Compara pasar historial completo vs `HandoffPacket` mínimo con redacción + IDs críticos y punteros a artefactos. ¿Qué riesgo específico mitiga en incidentes SRE?
3. **Consenso y Abstención Honesta (Flujo B):**
   - Si 2 de 5 subagentes de investigación reportan que `"deploy_7"` rompió `/signin` pero la telemetría tiene un hueco de logs pre-deploy de 15 minutos, ¿qué política debe regir al sintetizador y qué métricas de verificación aplicarías en el gate final?
