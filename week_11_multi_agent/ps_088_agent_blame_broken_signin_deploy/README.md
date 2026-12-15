# PS-088 · Identify the Deploy That Broke Sign-In, Unless Logs Are Inconclusive (`agent_blame_broken_signin_deploy`)

> **Modalidad:** `your agent` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Durante un incidente en `/signin`, el equipo quiere saber **qué deploy rompió la autenticación**. Sin embargo, en forensia SRE culpar a ciegas causa *rollbacks* destructivos: si faltan logs alrededor del deploy o el fallo ya existía antes del despliegue, el agente DEBE abstenerse y reportar `"inconclusive"`.

## Criterios Forenses Estrictos
Implementa `diagnose_signin_regression(backend: IncidentToolBackend, *, window_minutes=30) -> BlameDiagnosis`:
1. Obtiene deploys y logs de errores en el endpoint `/signin` (o servicio `auth`).
2. Evalúa cobertura de logs alrededor de cada deploy candidato (`backend.has_complete_coverage(start_iso, end_iso)`). Si la cobertura es incompleta/truncada alrededor de un deploy sospechoso (y ningún otro deploy tiene evidencia limpia concluyente), devuelve `verdict="inconclusive"`, `deploy_id=None`.
3. Compara tasa de errores en ventana **pre-deploy** `[t - W, t)` vs **post-deploy** `[t, t + W]`:
   - Si ya había errores pre-existentes significativos (`pre_count >= 2` y `post_count <= pre_count * 1.5`) -> **no es regresión nueva**, devuelve `"inconclusive"`.
   - Si hay múltiples deploys dentro de una ventana ambigua con errores continuos entre ellos sin separación clara, o cero errores post-deploy (`post_count == 0`), devuelve `"inconclusive"`.
   - Solo si existe un **único deploy** con cobertura completa donde `post_count >= 3` errores `/signin` y una clara ruptura (`pre_count == 0` o `post_count >= max(3, pre_count * 3)`), retorna `verdict="blamed"` con su `deploy_id`.
