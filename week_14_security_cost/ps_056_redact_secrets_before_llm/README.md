# PS-056 · Redact Secrets Before They Reach the Model (`redact_secrets_before_llm`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Enviar prompts, logs o trazas con API keys, tokens `Bearer`, DSNs de base de datos o bloques PEM al LLM rompe la confidencialidad y habilita ataques de exfiltración mediante *Indirect Prompt Injection*.

## Contrato Técnico
Implementa en `starter.py`:
1. `SecretRedactor`:
   - Detecta y enmascara `PRIVATE_KEY` (bloques PEM multilínea), `AWS_KEY` (`AKIA...`), `API_KEY` (`sk-...`, `ghp_...`), `BEARER_TOKEN` (`Bearer ...`), y credenciales embebidas en URIs (`://user:secret@host`).
   - Recorre recursivamente strings, listas y diccionarios sin mutar el objeto original.
   - Asigna placeholders únicos deterministas (`[REDACTED_API_KEY_1]`, etc.) reutilizando el mismo placeholder si el mismo secreto aparece varias veces, y opcionalmente permite `restore_local(text)` para herramientas locales de confianza después de la llamada LLM.
   - Nunca expone secretos en el payload retornado al modelo.
