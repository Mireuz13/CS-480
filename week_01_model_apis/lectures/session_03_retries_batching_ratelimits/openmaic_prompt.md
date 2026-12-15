# Configuración Lista para OpenMAIC — Semana 1 · Sesión 3

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en pizarra cómo clasificar errores reintentables (429, 500, 502, 503, 504, timeout) frente a errores fatales (400, 401, 403, 404), implementar Exponential Backoff con Full Jitter (random.uniform(0, cap)) respetando siempre el header Retry-After para eliminar el problema de Thundering Herd, y orquestar lotes concurrentes respetando límites de RPM y TPM al mismo tiempo.
2. Compañero Estudiante Escéptico ("Mateo"): En el minuto 10 cuestiona al profesor diciendo que esperar el 2**attempt completo protege mejor al servidor que sortear un tiempo aleatorio con Full Jitter, y que un asyncio.Semaphore(5) ya basta para no exceder rate limits en batching, forzando la demostración en pizarra de olas sincronizadas y la diferencia entre concurrencia en vuelo, RPM y TPM.

Estructura estricta:
- Escena 1 (2 min): Los 4 desastres de producción (reintentar 400/401, Thundering Herd sin jitter, ignorar Retry-After y quemar TPM con un Semaphore simple).
- Escena 2 (6 min): Diagrama Mermaid del clasificador de errores + admisor dual RPM/TPM con analogía de la autopista de doble peaje.
- Escena 3 (6 min): Traza de 500 workers con y sin Full Jitter, regla de admisión RPM+TPM y debate con Mateo.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (Retry-After mayor que el jitter sorteado, aborto inmediato en 400/401/403/404, deadlock cuando item > TPM o pérdida de orden en batch).
- Escena 5 (2 min): Reto relámpago en pantalla y llamado a abrir week_01_model_apis/ps_003_retry_failed_model_call/starter.py y week_01_model_apis/ps_038_batch_calls_rate_limit/starter.py.
```
