# OpenMAIC Prompt — Sesión 01: Colas de Trabajo y Health Checks

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre workers con colas de trabajo (`ps_095`) y health checks que respetan el warm-up (`ps_096`).

## Escena 1 (Min 0–2) · El misterio del CrashLoopBackOff a los 20 segundos
Describe un worker LLM pesado que muere reiniciado justo antes de completar la carga de modelos porque su probe de liveness no conoce la fase de warm-up.

## Escena 2 (Min 2–8) · Colas con ACK/DLQ y Probes desacoplados en pizarra
Dibuja la arquitectura de cola con `visibility_timeout` / `DLQ` (`ps_095`) junto a la máquina de estados `starting -> ready -> unhealthy` distinguiendo **Startup**, **Readiness** y **Liveness**.

## Escena 3 (Min 8–14) · ¿Por qué no alargar Liveness en lugar de separar Startup?
El Escéptico sugiere fijar `liveness_period = 60s`; el Profesor explica por qué eso degrada la detección de deadlocks reales en tráfico vivo de 10s a varios minutos.

## Escena 4 (Min 14–18) · 3 fallos silenciosos en health checks y colas
Analiza CrashLoopBackOff por liveness prematuro, tráfico 500 por readiness prematuro y pérdida silenciosa de tareas en `pop()` sin ACK.

## Escena 5 (Min 18–20) · Reto `t = 12s` y paso a los laboratorios
Evalúa readiness vs liveness en `t=12s` bajo `warmup=30s` y dirige a `ps_095` y `ps_096`.
