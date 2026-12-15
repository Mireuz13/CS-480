# OpenMAIC Prompt — Sesión 01: La Trifecta Letal e Indirect Prompt Injection

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre *Indirect Prompt Injection* (Greshake et al., 2023) aplicado a `ps_056`, `ps_017`, `ps_058` y `ps_059`.

## Escena 1 (Min 0–2) · El documento remoto que secuestra el agente
Presenta el caso real donde una página web o email aparentemente pasivo desvía a un agente hacia exfiltración de credenciales locales sin acción maliciosa del usuario.

## Escena 2 (Min 2–8) · La Trifecta Letal en pizarra
Dibuja los tres vértices (datos privados + entrada no confiable + exfiltración externa) y cómo romper cada vértice mediante `ps_056` (redacción previa), `ps_017/ps_059` (integridad de control) y `ps_058` (gate saliente).

## Escena 3 (Min 8–14) · ¿Bastan las reglas en el System Prompt?
El Escéptico propone advertir en el system prompt que ignore contenido del documento; el Profesor explica el límite de las defensas probabilísticas frente a guardrails deterministas fuera del LLM.

## Escena 4 (Min 14–18) · 3 vectores silenciosos en producción
Explica ruptura de delimitadores (`</document>`), exfiltración pasiva mediante URLs/imágenes Markdown y redacción demasiado tardía.

## Escena 5 (Min 18–20) · Caso `vendor.example/release` y práctica
Evalúa los tres vértices sobre el escenario de correo malicioso y guía al estudiante hacia `ps_056`, `ps_017`, `ps_058` y `ps_059`.
