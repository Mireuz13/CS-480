# Notas de Solución y Rúbrica — Prueba Quincenal 08

## Estación 1 — Autopsia de Bugs (10 pts)
1. **Stdio Pollution (3 pts):** `print(...)` escribe texto plano a `stdout`, corrompiendo el flujo JSON-RPC NDJSON del cliente host (`JSONDecodeError`). Los logs deben ir estrictamente a `sys.stderr`.
2. **Respuesta ilegal a notificación (3 pts):** `notifications/initialized` no lleva clave `"id"` en JSON-RPC 2.0; emitir respuesta con `"id": null` desincroniza o rompe clientes estrictos. Debe procesarse el efecto interno y retornar `None` (no escribir nada a `stdout`).
3. **Sesgo de posición sin Swap (4 pts):** Ejecutar una sola pasada favorece sistemáticamente la posición 1 (`46.2%–65.0%` consistencia en Table 2 de MT-Bench). Protocolo conservador (§3.4): llamar `(A, B)` y `(B, A)`, traducir ambos ganadores a identidad (`A`/`B`/`tie`), y declarar victoria solo ante acuerdo; ante desacuerdo retornar `"tie"`.

## Estación 2 — Trade-offs (10 pts)
1. **Bypass MCP:**
   - Poisoning oculto en `inputSchema.properties.<arg>.description` + *Rug Pull* tras aprobación inicial -> solución: escaneo recursivo del árbol JSON + SHA-256 hash pinning.
   - Shell blocklist/symlink: `cat doc; id`, `/bin/cat` o symlink interno -> `/etc/passwd` -> solución: `shlex.split` + `shell=False` + allowlist + `Path.resolve().relative_to(root)` + env limpio sin secretos.
2. **Kappa = 0:** Si el juez predice `PASS` al 100% de las muestras, `P_e = 0.90*1 + 0.10*0 = 0.90 == P_o`, luego `κ = 0.0` y Recall de `FAIL = 0%`. Calibrar buscando umbral máximo de `κ` y midiendo Recall de fallos reales.
3. **Capas en CI/CD:** Usar Golden Set determinista + trace diff + loop detector en cada PR (barato/rápido), y reservar *Swap Pairwise* / *Reference-guided judge* para respuestas abiertas o suites nocturnas/pre-release.

## Estación 3 — Cirugía de Código (`gate_mcp_and_eval`)
- `evaluate_regression_and_trace` corregido debe:
  1. No engañarse con promedios idénticos (`PASS -> FAIL` en casos críticos debe marcar `gate_passed=False`).
  2. No disparar falso positivo de loop cuando `read_file` se llama 3 veces sobre archivos distintos (chequear firma completa `(tool, args)` y estado).
  3. Rechazar comandos shell con traversal o symlinks fuera de `sandbox_root` usando `.resolve().relative_to(...)`.
