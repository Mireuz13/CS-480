# `py_02` — Contratos Estructurales con `Protocol` y `Generic[T]` (`py_02_protocols_and_generics`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Desacoplar la lógica de negocio de un agente (`AgentService`) de sus implementaciones concretas usando interfaces estructurales (`typing.Protocol` `@runtime_checkable`) y un repositorio genérico (`Generic[T]`) sin herencia explícita.

## ¿Qué se rompe en producción sin esto?
Cuando `AgentService` acopla sus imports a `OpenAIClient` o `PostgresRepository` mediante herencia rígida, cada test unitario termina necesitando credenciales reales o contenedores Docker, y cambiar de proveedor de LLM rompe docenas de clases base. Con *duck typing* estático (`Protocol`), cualquier fake minimalista funciona en tests sin heredar de nada.

```text
  FakeClient (sin herencia) ──satisfies──▶ ModelClient (@runtime_checkable Protocol)
                                                  ▲
                                                  │ inyección estructural
                                            AgentService
                                                  │
                                                  ▼
  InMemoryRepository[AgentRun] ──satisfies──▶ Repository[T] (@runtime_checkable Protocol)
   (hereda de Generic[T], NO de Repository)
```

## Contrato de Clases y Protocolos (`starter.py`)

1. **Contratos estructurales (`@runtime_checkable`):**
   - `Identifiable(Protocol)`: expone `@property def id(self) -> str`.
   - `ModelClient(Protocol)`: expone `def generate(self, prompt: str, *, max_tokens: int = 256) -> str`.
   - `Repository(Protocol[T])` (con `T = TypeVar("T", bound=Identifiable)`): expone `save(item: T) -> None`, `get(item_id: str) -> T | None`, `delete(item_id: str) -> bool`, `list_all() -> list[T]`.

2. **`AgentRun`** (`@dataclass(frozen=True, slots=True)`):
   - Campos: `id: str`, `prompt: str`, `output: str` (cumple `Identifiable` sin heredar de él).

3. **`InMemoryRepository(Generic[T])`**:
   - **No** hereda de `Repository`.
   - `save(item: T) -> None`: guarda o actualiza el elemento usando `item.id`; lanza `ValueError` si `item.id` está vacío o solo tiene espacios.
   - `get(item_id: str) -> T | None`: devuelve el elemento o `None`.
   - `delete(item_id: str) -> bool`: elimina por `item_id` y retorna `True` si existía, `False` si no.
   - `list_all() -> list[T]`: retorna una lista nueva en orden de inserción (sin exponer el diccionario interno).

4. **`AgentService`**:
   - `__init__(client: ModelClient, repository: Repository[AgentRun]) -> None`: valida con `isinstance(..., ModelClient)` e `isinstance(..., Repository)` y lanza `TypeError` si algún colaborador no cumple el protocolo.
   - `run(run_id: str, prompt: str, *, max_tokens: int = 256) -> AgentRun`: valida `run_id`/`prompt` no vacíos y `max_tokens > 0` (`ValueError`), llama `client.generate(prompt, max_tokens=max_tokens)`, guarda el `AgentRun` y lo retorna.
   - `get_run(run_id: str) -> AgentRun | None` y `list_runs() -> list[AgentRun]`.

## Casos Borde que tu Código Debe Resistir
- `Repository not in InMemoryRepository.__mro__` y `Identifiable not in AgentRun.__mro__` (cero herencia de protocolos).
- Clases fake escritas ad-hoc en los tests que no heredan de ningún protocolo pasan `isinstance` y operan con `AgentService`.
- Sobrescribir un `id` existente en `InMemoryRepository.save` actualiza el registro sin duplicarlo en `list_all()`.
- Rechazar colaboradores inválidos (`TypeError`) y parámetros vacíos o `max_tokens <= 0` (`ValueError`).

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_02_protocols_and_generics/test_solution.py -v
```
