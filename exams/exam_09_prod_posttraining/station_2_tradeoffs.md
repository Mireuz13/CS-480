# Estación 2 — Decisiones de Arquitectura y Trade-offs (15 min)

## Escenario de Producción
Debes llevar a producción un agente empresarial con tráfico mixto (**60% consultas híbridas** que exigen generar patches de código *y* citar fuentes RAG internas en la misma respuesta) manejando documentos públicos + repositorios privados con API keys.

## Preguntas de Arquitectura
1. **Seguridad y Eficiencia (`Indirect Prompt Injection` + `FrugalGPT`):**
   - Tienes los 3 vértices de la **Trifecta Letal** activos y el costo mensual de GPT-4 alcanzó `$40k`. Propón la arquitectura exacta combinando **redacción previa (`ps_056`) + gate de exfiltración (`ps_058`) + caché semántico aislado por tenant + cascada FrugalGPT (`ps_052`)**. Cita por qué FrugalGPT logra reducir costos hasta `98%` (o `+4%` exactitud al mismo costo) y qué falla si omites `tenant_id` en el caché semántico.
2. **Post-Training: SFT + RLVR (GRPO) sin Reward Hacking:**
   - Explica por qué **GRPO** reduce VRAM frente a PPO clásico y describe una estrategia concreta de recompensa verificable + *dynamic filtering* cuando varios prompts tienen varianza de recompensa cero ($\sigma_G = 0$), además de cómo evitar *length hacking* y *test tampering*.
3. **Multi-LoRA Routing vs. TIES Model Merging:**
   - Con un **60% de consultas híbridas (`coding_tools + rag_citations`)**, ¿por qué un router Multi-LoRA simple sufre degradación en esas consultas y cómo resuelve el problema la fusión en espacio de pesos (**TIES-Merging**)? ¿Qué compuerta de evaluación (`MP10`) aplicarías antes de promover el modelo fusionado?
