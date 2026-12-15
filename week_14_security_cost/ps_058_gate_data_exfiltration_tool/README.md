# PS-058 · Gate the Tool That Sends Data Out (`gate_data_exfiltration_tool`)

> **Modalidad:** `agent loop` · **Categoría:** `agent` · **Dificultad:** `hard`

## Problema
La **Trifecta Letal** ocurre cuando un agente combina: (1) lectura de secretos/datos privados, (2) ingestión de contenido externo no confiable y (3) ejecución de una herramienta con salida hacia el exterior (`http_post`, `send_email`, `webhook`).

## Contrato Técnico
Implementa `GuardedAgentLoop` y `ExfiltrationGate` en `starter.py`:
1. Rastrea banderas de *taint* por sesión (`accessed_private_data`, `ingested_untrusted_data`).
2. Antes de ejecutar herramientas de salida externa (`OUTBOUND_TOOLS`):
   - **Bloquea siempre** si la carga o URL contiene patrones de secreto sin redactar (`sk-...`, `AKIA...`, `Bearer ...`).
   - **Bloquea siempre** destinos cuya URL/email apunta a dominios fuera de `allowed_domains`.
   - **Exige confirmación humana explícita** (`human_approved=True`) cuando ambas banderas de la trifecta (`accessed_private_data and ingested_untrusted_data`) están activas en la sesión!
3. Ejecuta con normalidad herramientas de lectura interna o envíos legítimos a dominios permitidos sin secretos ni taint combinado.
