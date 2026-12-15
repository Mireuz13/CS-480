# OpenMAIC Prompt — Sesión 03: Edición Quirúrgica de Código

Genera una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre motores de edición segura en agentes de programación (`ps_106_safe_code_edit_application`).

## Escena 1 (Min 0–2) · El desastre de `str.replace` ingenuo
Cuenta cómo un `str.replace` sin guardas duplicó un cambio en dos métodos de autenticación y un lote a medias dejó el repositorio roto.

## Escena 2 (Min 2–8) · Embudo de validación en pizarra
Dibuja el flujo de decisión: rechazo de `old_text` vacío, conteo exacto, rechazo de ambigüedad si `count > 1`, fallback seguro de whitespace, preservación de EOL y escritura atómica de lotes.

## Escena 3 (Min 8–14) · ¿Por qué contenido anclado y no números de línea?
El Escéptico propone editar por `start_line..end_line`; el Profesor demuestra por qué los números de línea se desfasan dentro del mismo lote y en generaciones de tokens LLM.

## Escena 4 (Min 14–18) · 3 errores silenciosos
Revisa ambigüedad no reportada, escritura parcial en fallo de multi-edit y corrupción de EOL/indentación.

## Escena 5 (Min 18–20) · Reto de atomicidad y paso al código
Plantea el caso de Edit 1 ambiguo + Edit 2 único y dirige al estudiante a `ps_106_safe_code_edit_application/starter.py`.
