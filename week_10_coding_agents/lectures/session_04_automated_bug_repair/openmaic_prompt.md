# OpenMAIC Prompt — Sesión 04: Reparación Automatizada de Bugs y Pi-Style Agent

Actúa una sesión OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre depuración sistemática de código y agentes minimalistas estilo *Pi* (`ps_032`, `ps_033`, `ps_034`, `ps_082`, `mp09_pi_style_coding_agent`).

## Escena 1 (Min 0–2) · 4 bugs silenciosos reales
Presenta los 4 fallos aparentemente inofensivos (`word_count`, comas de miles `>$999`, guiones consecutivos en slugs y prefijo postal `IV` de Inverness).

## Escena 2 (Min 2–8) · Loop Pi-Style en pizarra
Dibuja el bucle compacto `Reproducir -> Localizar invariante -> Edit quirúrgico -> Compactar log -> Suite completa` que guía `mp09_pi_style_coding_agent`.

## Escena 3 (Min 8–14) · Anti-parches vs Causa Raíz
El Escéptico sugiere un `if postcode.startswith('IV'):` rápido; el Profesor demuestra por qué falla con `iv30` o prefix shadowing y enseña a extraer el área postal completa y generalizar expresiones regulares.

## Escena 4 (Min 14–18) · 3 fallos silenciosos al reparar código
Analiza el hardcoding del fixture de prueba, prefix shadowing en tablas de ruteo y explosión de contexto por logs largos de `pytest`.

## Escena 5 (Min 18–20) · Llamado a la práctica
Explica que en `ps_032..034` y `ps_082` los archivos `starter.py` ya compilan pero esconden bugs silenciosos: correr `pytest` primero es la llave de entrada antes de pasar a `mp09`.
