# OpenMAIC Prompt — Sesión 04: Sandboxing de Ejecución Shell

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre ejecución confinada de comandos shell (`ps_055_sandbox_shell_tool`) y su exposición detrás de MCP stdio (`minilab_12_stdio_sandboxed_mcp`).

## Escena 1 (Min 0–2) · El fracaso de las listas negras y `shell=True`
Demuestra cómo `subprocess.run(..., shell=True)` + blocklist cae ante `;`, `$(...)`, symlinks y comillas partidas.

## Escena 2 (Min 2–8) · Defensa en profundidad en pizarra
Dibuja las 6 capas: rechazo léxico de metacaracteres -> `shlex.split` + `shell=False` -> allowlist de binarios -> validación de flags -> confinamiento real con `Path.resolve().is_relative_to(root)` -> entorno limpio + timeout + límite de bytes.

## Escena 3 (Min 8–14) · ¿Basta `shell=False` sin allowlist ni confinamiento de rutas?
El Escéptico sugiere confiar solo en `shell=False`; el Profesor explica ataques mediante flags peligrosos (`find -exec`), path traversal (`../`), symlinks externos y herencia de secretos en `os.environ`.

## Escena 4 (Min 14–18) · 3 fallos silenciosos en sandboxes
Analiza fuga de variables de entorno, bypass por symlinks y agotamiento de memoria por salida sin tope.

## Escena 5 (Min 18–20) · Checklist práctico y puente a `minilab_12`
Evalúa las solicitudes A/B/C y dirige al estudiante hacia `ps_055` y `minilab_12_stdio_sandboxed_mcp`.
