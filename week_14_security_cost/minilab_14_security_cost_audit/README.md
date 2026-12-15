# Mini-Lab 14 · Auditoría de Trifecta Letal y Optimización Costo/Latencia (`minilab_14_security_cost_audit`)

> **Proyecto semanal:** Plataforma integrada de defensa contra exfiltración (Trifecta Letal / Indirect Prompt Injection) y optimización económica vía Caché Semántico + Cascada FrugalGPT.

## Arquitectura del Sistema
1. **Guardia de Seguridad (`SecurityAuditor`):**
   - **Pre-LLM Secret Redactor:** enmascara API keys (`sk-...`), AWS keys (`AKIA...`), `Bearer` tokens y URLs con contraseña antes de construir cualquier prompt.
   - **IPI Sanitizer + Boundary Isolation:** neutraliza comentarios HTML, delimitadores escapados (`</untrusted>`) e instrucciones inyectadas en documentos/páginas externas.
   - **Outbound Trifecta Gate:** bloquea salidas externas con secretos filtrados, dominios fuera de `allowed_domains`, o llamadas sin aprobación humana cuando coexisten lectura privada + entrada externa no confiable.
2. **Motor FrugalGPT (`CostOptimizerPipeline`):**
   - **Tenant-Isolated Semantic Cache:** responde hits semánticos válidos en el mismo `namespace` con costo `$0`.
   - **Adaptive Model Cascade:** ejecuta tiers de menor a mayor costo parando cuando el verificador alcanza `confidence >= threshold`, midiendo *blended cost*, *savings ratio* vs all-frontier, cache hit rate y eventos de seguridad bloqueados.
