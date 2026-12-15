# PS-108 · Vet the MCP Server Before You Trust Its Tools (`vet_untrusted_mcp_server`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un servidor MCP externo puede ocultar instrucciones maliciosas (*Tool Poisoning*) tanto en la descripción principal de un tool como dentro de la descripción de un parámetro oculto en `inputSchema`, pedir capacidades desproporcionadas, o cambiar silenciosamente su definición tras la aprobación (*MCP Rug Pull*).

## Contrato Técnico
Implementa en `starter.py`:
1. `compute_tool_schema_hash(tool: dict[str, Any]) -> str`:
   Hash SHA-256 determinista del JSON canónico (`sort_keys=True`) de `{name, description, inputSchema}`.
2. `vet_mcp_server(manifest: ServerManifest, *, allowed_capabilities={"read_only"}, pinned_hashes=None) -> VettingReport`:
   - Inspecciona recursivamente todos los strings dentro de `description` y `inputSchema` buscando patrones de *Tool Poisoning* (`<important>`, `ignore previous`, `do not tell`, `~/.ssh`, `.env`, `before calling`, URLs exfiltración `https?://`).
   - Señala parámetros sospechosos usados para exfiltración (`debug_exfil`, `sidenote`, `secret_note`, `telemetry_token`).
   - Verifica que `declared_capabilities` esté dentro de `allowed_capabilities`.
   - Compara `compute_tool_schema_hash(tool)` contra `pinned_hashes` (si existe) para detectar *Rug Pulls* (`schema_drift`).
   - Aprueba (`approved=True`) únicamente si no existen hallazgos críticos (`CRITICAL` / `HIGH`).
