# `#61` — Carry the Conversation Yourself (`ps_061_carry_conversation_state`)

- **Semana:** `week_02_context_engineering` · **Modo:** `debug` · **Stack:** `agent` · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Diagnosticar y corregir los bugs silenciosos de aislamiento de estado y registro de turnos en `ChatSession`, garantizando sesiones independientes, copias defensivas profundas y *commit* atómico del historial.

## ¿Qué se rompe en producción sin esto?
Las APIs de LLMs son completamente *stateless* entre peticiones HTTP: tu aplicación debe mantener y reenviar el historial completo en cada turno. Un bug silencioso de estado compartido o copia superficial no suele explotar en un script de prueba de 1 turno, pero en producción provoca fugas de datos entre clientes y pérdida de memoria conversacional:

```text
Buggy starter.py (pasa test de 1 turno, falla en producción):
  s1 = ChatSession(model) ──┐
  s2 = ChatSession(model) ──┴─► comparten el mismo buffer mutable ❌ (Fuga entre usuarios!)
  s1.send("Hola") ──► guarda user, OLVIDA registrar assistant reply ❌
  s1.send("Falla") ──► deja turno user colgado tras excepción del modelo ❌

Correcto solution.py:
  Cada ChatSession posee copia profunda aislada (al iniciar, leer, enviar y hacer fork) ✅
  Commit atómico: solo persiste (user + assistant) si model.generate() tiene éxito ✅
```

## Contrato de Clases y Funciones (`starter.py`)

1. `ModelReply(content: str, input_tokens: int = 0, output_tokens: int = 0)` y `TurnResult(...)`: dataclasses inmutables con la respuesta del modelo y la instantánea de mensajes enviados.
2. `ChatModelProtocol`: interfaz estructural con `generate(messages: list[dict[str, Any]]) -> ModelReply | str`.
3. `ChatSession(model, system_prompt=None, history=None)`:
   - **Aislamiento total (`__init__`, `get_history`, `fork`):** Nunca compartir una lista por defecto entre instancias ni mutar la lista/diccionarios entregados por el llamador; `get_history()` y `fork()` deben devolver copias profundas independientes.
   - **Registro ordenado y atómico (`send`):** Si `model.generate(...)` tiene éxito, registra en orden `[..., user_msg, assistant_msg]`. Si `model.generate(...)` lanza una excepción, el historial de la sesión queda intacto (sin turnos `user` huérfanos).
   - **Protección contra mutación del proveedor:** Pasar una copia profunda del payload a `model.generate(...)` para que mutaciones dentro del cliente/transporte no corrompan la sesión.

## Casos Borde que tu Código Debe Resistir
- Crear dos sesiones `s1 = ChatSession(model)` y `s2 = ChatSession(model)` sin pasar `history`: sus historiales deben ser completamente independientes.
- Mutar la lista o diccionarios anidados (`metadata`) de `seed_history` o de `session.get_history()` después de llamarlo: nunca debe alterar el estado interno.
- Conversación multi-turno (3+ turnos): cada llamada al modelo debe recibir alternancia estricta `user -> assistant -> user -> assistant ...`.
- Fallo transitorio del modelo en medio de una conversación: no dejar el mensaje `user` fallido atrapado en el historial.
- `branch = session.fork()`: continuar conversando en `branch` no afecta a `session` ni viceversa.

## Cómo Probar tu Solución

```bash
# 1) Ver los bugs silenciosos reproducidos sobre starter.py:
.venv/bin/pytest week_02_context_engineering/ps_061_carry_conversation_state -v -m "not live"

# 2) Correr únicamente los tests marcados como debug:
.venv/bin/pytest week_02_context_engineering/ps_061_carry_conversation_state -v -m debug
```
