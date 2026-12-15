# PS-042 · Route Tickets to Specialist Agents Without Ping-Pong (`specialist_agent_handoff`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con router/especialistas mock) · **Dificultad:** `medium`

## Problema
En sistemas de soporte multi-agente, un agente general clasifica el ticket y lo transfiere al especialista correcto (`billing`, `security`, `infra`). Sin protecciones de trazabilidad y detección de ciclos, dos especialistas pueden rebotarse el ticket indefinidamente (*ping-pong*).

## Contrato Técnico
Implementa en `starter.py`:
- `route_with_specialists(ticket_id, user_message, router, specialists, *, max_hops=4, fallback_agent="general") -> HandoffOutcome`:
  1. Clasifica el mensaje usando `router.classify(...)` seleccionando un especialista registrado (o `fallback_agent` si la ruta no existe).
  2. Ejecuta hasta `max_hops` saltos pasando el historial compacto (`trace_id`, `visited_agents`, `hop_count`).
  3. Si un especialista solicita transferir (`handoff_to`) a un agente **ya visitado**, a uno desconocido, o si se excede `max_hops`, detiene la cadena limpiamente marcando `escalated_to_human=True` y devolviendo un resumen claro.
