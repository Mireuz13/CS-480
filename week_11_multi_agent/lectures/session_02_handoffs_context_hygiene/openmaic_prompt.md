# OpenMAIC Prompt — Sesión 02: Handoffs entre Especialistas e Higiene de Contexto

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre traspaso entre agentes especialistas (`ps_042`) y minimización segura de contexto (`ps_090`).

## Escena 1 (Min 0–2) · El costo oculto de pasar todo el historial
Expón cómo enviar 60 turnos crudos a un subagente desperdicia presupuesto, filtra credenciales y confunde la intención actual del usuario.

## Escena 2 (Min 2–8) · El Handoff Packet en pizarra
Dibuja la arquitectura Router -> Compressor/Scrubber -> HandoffPacket estructurado (`goal`, `verified_facts`, `visited_agents`, `budget`) -> Especialista.

## Escena 3 (Min 8–14) · Pérdida de detalle vs Contexto Limpio
El Escéptico teme perder pistas importantes al resumir; el Profesor responde con el patrón *summary + pointer references* bajo demanda y muestra la guarda anti-ping-pong (`hop_count`).

## Escena 4 (Min 14–18) · 3 errores silenciosos en handoffs
Repasa ping-pong infinito, fuga de PII/API keys y truncamiento ingenuo que mutila IDs críticos.

## Escena 5 (Min 18–20) · Caso práctico exprés
Presenta el ticket con `api_key=sk-live-1234` + `"INV-404"` y dirige a `ps_042` y `ps_090`.
