# PS-083 · Search the Repo for the Prod Sign-In TTL (`search_prod_signin_ttl`)

> **Modalidad:** `search session` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Necesitas descubrir cuál es el **TTL vigente de sesión de `signin` en producción** dentro de un repositorio con múltiples entornos (`dev`, `staging`, `prod`), comentarios obsoletos y valores por defecto en el código Python.

## Contrato Técnico
Implementa en `starter.py`:
- `find_prod_signin_ttl(tools: WorkspaceSearchTools) -> TTLFinding`:
  - Usa exclusivamente `tools.list_files()`, `tools.read_file()` y `tools.grep_text()` (el agente no adivina rutas fijas mágicas).
  - Descarta archivos o bloques de `dev`, `staging`, `test` y comentarios (`#`, `//`).
  - Convierte duraciones (`"15m"`, `"2h"`, `"900s"`, `900`) a **segundos enteros**.
  - Si hay configuración explícita de `prod` (p. ej. `env/prod.*`, `config/prod.*`, `.env.prod`) y un fallback en código (`DEFAULT_SIGNIN_TTL`), respeta la precedencia de producción.
  - Lanza `ValueError` si no existe valor de producción unívoco.
