# `w00_01` — Tipado Estricto y Validación con Pydantic v2 (`w00_01_pydantic_typing`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `stack` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Dominar la frontera entre tipado estático (`TypedDict`), modelos internos inmutables (`dataclass`) y validación estricta en tiempo de ejecución con Pydantic v2 (`BaseModel`, `Field`, `ConfigDict(extra="forbid")`, `@field_validator`, `model_validate_json`).

## ¿Qué se rompe en producción sin esto?
Confiar en `TypedDict` o `dict[str, Any]` en la frontera de una API o LLM crea una falsa sensación de seguridad: `TypedDict` desaparece en tiempo de ejecución y deja pasar campos extra maliciosos, `confidence=4.2` o tipos corruptos. Usar Pydantic v2 solo en la frontera externa y `dataclass(frozen=True, slots=True)` para metadatos internos evita errores silenciosos sin sacrificar velocidad.

```text
  JSON crudo / dict externo          Frontera Pydantic v2                 Dominio interno confiable
  ─────────────────────────   ───────────────────────────────────   ──────────────────────────────
  RawEventDict (TypedDict) ──▶ ToolInvocation (extra="forbid")  ──▶  ToolMetadata (@dataclass)
  (solo chequeo mypy/IDE)      ModelResponsePayload (field_validator) (frozen=True, slots=True)
```

## Contrato de Tipos y Funciones (`starter.py`)

1. `RawEventDict(TypedDict)` *(ya definido como contrato estático)*:
   - Claves: `tool_name: str`, `arguments: dict[str, Any]`, `confidence: float`.

2. `ToolMetadata` (`@dataclass(frozen=True, slots=True)`):
   - Campos: `name: str`, `version: str = "1.0.0"`, `timeout_seconds: float = 5.0`, `requires_confirmation: bool = False`.
   - En `__post_init__`, rechaza `name` o `version` vacíos/solo espacios y `timeout_seconds <= 0` lanzando `ValueError`.

3. `ToolInvocation(BaseModel)`:
   - `model_config = ConfigDict(extra="forbid")`.
   - Campos:
     - `tool_name: str = Field(..., min_length=1)` — validado con `@field_validator("tool_name")` que hace `.strip()` y exige patrón `^[a-zA-Z_][a-zA-Z0-9_-]*$` (si no cumple, lanza `ValueError`).
     - `arguments: dict[str, Any] = Field(default_factory=dict)`.
     - `confidence: float = Field(default=1.0, ge=0.0, le=1.0)`.

4. `ModelResponsePayload(BaseModel)`:
   - `model_config = ConfigDict(extra="forbid")`.
   - Campos: `request_id: str`, `model: str`, `answer: str`, `tool_calls: list[ToolInvocation] = Field(default_factory=list)`, `total_tokens: int = Field(..., ge=0)`.
   - `@field_validator("request_id", "model", "answer")` hace `.strip()` y rechaza cadenas vacías o solo espacios (`ValueError`).

5. Funciones puente:
   - `validate_raw_event(raw_event: RawEventDict) -> ToolInvocation`: valida en runtime un `RawEventDict` usando `ToolInvocation.model_validate(...)`.
   - `parse_model_response(raw_json: str) -> ModelResponsePayload`: parsea y valida JSON directo con `ModelResponsePayload.model_validate_json(...)`.

## Casos Borde que tu Código Debe Resistir
- `RawEventDict` acepta cualquier clave extra en runtime si es un `dict` normal, pero `validate_raw_event` debe rechazarla (`extra="forbid"`).
- `tool_name` con espacios laterales (`"  buscar_orden  "`) se normaliza a `"buscar_orden"`; nombres con espacios internos (`"buscar orden"`) o dígito inicial (`"1tool"`) fallan.
- `confidence` fuera de `[0.0, 1.0]` o `total_tokens < 0` lanzan `pydantic.ValidationError`.
- JSON truncado, vacío o con campos desconocidos anidados dentro de `tool_calls` falla con `ValidationError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_01_pydantic_typing/test_solution.py -v
```
