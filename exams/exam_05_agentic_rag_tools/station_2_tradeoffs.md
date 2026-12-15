# Estación 2 — Decisión de Arquitectura y Trade-offs (15 min)

- **Prueba:** `exam_05_agentic_rag_tools` (Semanas 6 + 7)
- **Escenario:** Plataforma Multi-Tenant de Agentes Financieros con 70 Herramientas y Base Documental Estructural

## Restricciones Duras de Producción

Tu plataforma atiende a **1,000 agentes internos y clientes** conectando **70 herramientas** (`15,500` tokens si se inyectan todos los schemas completos en cada turno) junto con un motor de búsqueda documental técnica sobre runbooks Markdown y tickets:

- **Presupuesto máximo de esquema de herramientas por turno:** **`<= 1,800` tokens** (`~6–8` tools máximo).
- **Seguridad e idempotencia:**
  1. Un cliente con rol `"analyst"` jamás debe ver schemas `"finance_admin"` (como `wire_transfer` o `refund_charge`), ni un prompt malicioso debe alterar el `tenant_id` de búsqueda.
  2. El 30% de las preguntas combinan **2 documentos sin palabras puente evidentes** (*Multi-Hop*) o consultan manuales muy estructurados por secciones con códigos tipo `ERR_PAY_502`.
  3. Al fallar un argumento o devolver un error, el agente dispone de **máximo 2 auto-correcciones** para completar la llamada con exactitud sin entrar en bucle infinito ni reintentar mutaciones repetidas.

## Preguntas de Diseño (15 min)

1. **Tool Bloat vs. RBAC Dynamic Toolset Filtering (`<= 1,800 tokens`):**
   - **(a)** Compara inyectar las 70 tools usando *KV/Prompt Caching* estático vs. aplicar **Dynamic Toolset Filtering (RBAC primero -> Pinned core -> Top-K relevancia)**. Calcula el impacto en tokens si una sesión promedio dura `4` turnos y evalúa cómo cambian caché y tasa de error de selección del modelo.
   - **(b)** ¿Por qué las descripciones de las tools hermanas (`refund_charge` vs `cancel_subscription` vs `void_pending_auth`) requieren cláusulas contrastivas `DO NOT USE WHEN:` además de validación estricta `additionalProperties=False` en tiempo de despacho?
2. **RAG Estructural + Multi-Hop + CRAG:**
   - **(c)** Para manuales Markdown con códigos `ERR_PAY_502` y árboles de secciones claras, justifica cuándo elegir **Vectorless Structural RAG (BM25 + heading/title boost)** o **Small-to-Big** frente a chunking plano de tamaño fijo, y explica qué hace el evaluador **CRAG** cuando el puntaje máximo local cae a `0.18` (`lower=0.30`).
3. **Contrato de Errores Auto-Correctivos e Idempotencia de Reintentos:**
   - **(d)** Diseña la taxonomía exacta de respuesta cuando (i) `refund_charge(amount=True, curreny="EUR")` falla en validación, vs. (ii) `wire_transfer(...)` falla por permiso denegado (`analyst`), vs. (iii) un reintento automático después de un *timeout* parcial sobre una operación de pago.
