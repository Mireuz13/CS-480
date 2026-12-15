# Sesión 02 — Handoffs entre Especialistas e Higiene de Contexto

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_042_specialist_agent_handoff`, `ps_090_minimal_context_handoff`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Un agente *triage* recibe un chat de 60 turnos con saludos, capturas base64, logs de otro ticket y disculpas, y le pasa **todo el historial bruto** al agente especialista de facturación o seguridad:
- El especialista quema `12,000` tokens leyendo irrelevancias.
- Se filtra PII/tokens internos hacia un subagente de menor privilegio.
- El especialista cambia de idioma o responde sobre el síntoma viejo del turno 3 porque la intención actual quedó enterrada (*Lost in the Middle*).

**Regla Multi-Agente:** *Un handoff no es `copy-paste` de chat: es un **sobre tipado mínimo suficiente** (intent + hechos verificados + restricciones + budget).*

---

## Slide 2 (Min 2–8) · Modelo mental visual: Handoff Packet Minimalista

```mermaid
flowchart LR
    RAW["Historial bruto (60 turnos, PII, ruido)"] --> ROUTER["Triage / Classifier (ps_042)"]
    ROUTER --> HYG["Compressor / Scrubber (ps_090)"]
    HYG --> PKT["HandoffPacket mínimo (<= token_budget)\n- target_specialist\n- goal & constraints\n- verified_facts (IDs, montos)\n- redactions / policy_tags"]
    PKT --> SPEC1["Especialista Billing"]
    PKT --> SPEC2["Especialista Security / Auth"]
    PKT --> SPEC3["Especialista Infra"]
```

Pasamos de $O(\text{historial total})$ a $O(\text{hechos necesarios para el sub-objetivo})$: el subagente trabaja más rápido, con mayor precisión y menor superficie de fuga de datos.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Clasificación y ruteo explícito (`ps_042`):** mapear intención/severidad a un especialista válido (con *fallback* humano o triage general ante baja confianza), registrando `handoff_reason` y preservando `trace_id`.
2. **Prevenir ping-pong de handoffs:** incluir `hop_count` / `visited_agents` para impedir ciclos `Billing -> Tech -> Billing`.
3. **Destilación mínima de contexto (`ps_090`):**
   - Seleccionar solo mensajes/campos pertinentes al dominio destino.
   - Redactar PII/secretos innecesarios (`sk-...`, emails completos si basta `user_id`).
   - Recortar bajo presupuesto estricto de tokens manteniendo intactos IDs clave y restricciones duras.

> **Estudiante IA Escéptico:** *"Si comprimo tanto el contexto antes del handoff, ¿no corro el riesgo de perder justo el detalle raro que el especialista necesitaba para diagnosticar?"*
> **Profesor Senior:** *"Buen punto: por eso el paquete mínimo incluye **punteros/referencias** (`ticket_id`, `artifact_ref`, `log_window_id`) además del resumen estructurado. Si el especialista realmente necesita el log crudo, pide ese artefacto puntual bajo demanda sin contaminar el arranque."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Ping-pong infinito entre especialistas** | Triage envía a Tech, Tech reenvía a Billing y así 20 veces quemando cuota | Llevar `visited_specialists` + `max_hops` y escalar si se repite |
| **Fuga de secretos en el handoff** | Token `Bearer ...` de otro usuario queda copiado en el contexto del subagente | Filtro de redacción obligatorio + principio de mínimo privilegio por campo |
| **Resumen que trunca el ID clave** | Cortar el string por bytes mutila `order_id="ORD-99281"` convirtiéndolo en `"ORD-99"` | Truncar primero texto narrativo/chitchat; proteger campos estructurados obligatorios |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes un hilo de 1,800 palabras con: saludo, token `api_key=sk-live-1234`, una factura `"INV-404"` por `$420` cobrada dos veces, y queja sobre el clima. Tu presupuesto de handoff es `120` tokens.
1. ¿Qué especialista debe recibirlo? **Billing**, con `hop_count = 1`.
2. ¿Qué debes redactar/descartar obligatoriamente? Saluditos, clima y el `api_key`, conservando `"INV-404"` y el hecho de doble cobro `$420`.
3. Abre `ps_042_specialist_agent_handoff/starter.py` y `ps_090_minimal_context_handoff/starter.py`.
