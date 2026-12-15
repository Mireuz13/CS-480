# OpenMAIC Prompt — Sesión 01: Golden Sets, Regresiones y Suites Caza-Mutantes

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre Golden Sets (`ps_027`), detección de regresiones (`ps_041`) y diseño de tests que cazan mutantes (`ps_043`).

## Escena 1 (Min 0–2) · El ajuste inocente de prompt que rompe producción
Relata cómo subir métricas promedio oculta fallos críticos y cómo pruebas débiles pasan incluso contra código mutado.

## Escena 2 (Min 2–8) · Pipeline Golden Set + Gate de Regresión en pizarra
Dibuja cómo `v1` y `v2` corren sobre un Golden Set estratificado alimentando comparadores por segmento, severidad y transiciones `PASS -> FAIL`.

## Escena 3 (Min 8–14) · Promedios vs Regresiones por Caso + Mutantes
El Escéptico pregunta por qué bloquear si el promedio sube; el Profesor introduce regresiones enmascaradas (`PASS -> FAIL`) y pruebas de mutación para medir el valor real de una suite (`ps_043`).

## Escena 4 (Min 14–18) · 3 fallos silenciosos de evaluación
Repasa promedios engañadores, tests débiles que dejan vivir mutantes y sesgo de Golden Set fácil.

## Escena 5 (Min 18–20) · Caso `8/10 == 8/10` y práctica
Resuelve el reto de `c_02 critical` y dirige a `ps_027`, `ps_041` y `ps_043`.
