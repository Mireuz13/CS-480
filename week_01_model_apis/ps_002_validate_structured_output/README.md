# `#02` — Validate LLM Structured Output (`ps_002_validate_structured_output`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `stdlib` (`pydantic` v2) · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Extraer payloads JSON de respuestas de un LLM y validarlos con esquemas estrictos de **Pydantic v2** (`extra="forbid"`, rangos numéricos, `Enum` y `Literal`), devolviendo reportes estructurados (`ValidationReport` y `StructuredOutputError`) listos para retroalimentar al modelo en un bucle de autocorrección.

## ¿Qué se rompe en producción sin esto?
Un JSON sintácticamente válido no garantiza que cumpla el contrato de tu aplicación: el LLM puede inventar campos extra (`"confidence_note": "high"`), devolver un `float` fuera de `[0.0, 1.0]`, usar un valor fuera de un `Enum` (`"delete_all"`), o omitir campos obligatorios. Si lanzas un `ValidationError` crudo sin traducirlo a feedback estructurado, tu agente no puede corregir su salida en el siguiente turno.

```text
Respuesta LLM (texto o dict)
   │
   ├─► extract_json_payload() ──► dict JSON (limpia <think> y ```json```)
   │
   └─► validate_with_report(raw, Schema)
         ├── Válido   ──► (modelo Tipado, ValidationReport(valid=True, errors=()))
         └── Inválido ──► (None, ValidationReport(valid=False, errors=(...), repair_prompt=...))
                              └─► validate_structured_output() lanza StructuredOutputError(report)
```

## Contrato de Clases y Funciones (`starter.py`)

1. **Tipos de reporte y error (ya definidos en `starter.py`):**
   - `FieldErrorDetail` (`@dataclass(frozen=True, slots=True)`): `field_path: str`, `error_type: str`, `message: str`, `input_preview: str | None = None`.
   - `ValidationReport` (`@dataclass(frozen=True, slots=True)`): `valid: bool`, `schema_name: str`, `errors: tuple[FieldErrorDetail, ...] = ()`, `repair_prompt: str = ""`.
   - `StructuredOutputError(ValueError)`: almacena `self.report: ValidationReport` y expone un mensaje legible incluyendo `repair_prompt`.

2. **Esquema de dominio `AgentDecision(BaseModel)` + `DecisionAction(StrEnum)`:**
   - `DecisionAction`: `REPLY = "reply"`, `CALL_TOOL = "call_tool"`, `ESCALATE = "escalate"`.
   - `AgentDecision`: `model_config = ConfigDict(extra="forbid")`:
     - `action: DecisionAction` (obligatorio).
     - `priority: Literal["low", "medium", "high"]` (obligatorio).
     - `confidence: float = Field(..., ge=0.0, le=1.0)` (rechaza `bool` como `True`/`False`).
     - `summary: str = Field(..., min_length=1)` (hace `.strip()` y rechaza cadenas en blanco).
     - `tags: list[str] = Field(default_factory=list, max_length=5)`.

3. **Funciones a implementar:**
   - `extract_json_payload(raw_reply: str | Mapping[str, Any]) -> dict[str, Any]`:
     - Si recibe un `Mapping`, devuelve `dict(raw_reply)`.
     - Si recibe `str`, elimina bloques `<think>...</think>` (cerrados o truncados), prioriza bloques cercados ```` ```json ... ``` ```` / ```` ``` ... ``` ```` y luego escanea con `json.JSONDecoder().raw_decode`. Exige un `dict` JSON (si el primer contenedor JSON válido encontrado es una `list` o no hay JSON válido, lanza `ValueError`).
   - `format_repair_prompt(schema: type[BaseModel], errors: Sequence[FieldErrorDetail]) -> str`:
     - Si `errors` está vacío retorna `""`. Si hay errores, construye un prompt conciso con el nombre del esquema, los campos permitidos (`sorted(schema.model_fields.keys())`), cada `field_path` + `error_type` + `message` y la instrucción de devolver únicamente JSON válido.
   - `validate_with_report(raw_reply: str | Mapping[str, Any], schema: type[TModel]) -> tuple[TModel | None, ValidationReport]`:
     - Extrae el payload JSON y ejecuta `schema.model_validate(payload)`.
     - Si falla la extracción JSON o `ValidationError`, retorna `(None, ValidationReport(valid=False, ...))` con `FieldErrorDetail` ordenados y `repair_prompt` poblado.
     - Si pasa, retorna `(model_instance, ValidationReport(valid=True, schema_name=schema.__name__))`.
   - `validate_structured_output(raw_reply: str | Mapping[str, Any], schema: type[TModel]) -> TModel`:
     - Llama a `validate_with_report`; si `model is None`, lanza `StructuredOutputError(report)`.

## Casos Borde que tu Código Debe Resistir
- Campos extra no declarados en esquemas con `ConfigDict(extra="forbid")` deben producir `error_type == "extra_forbidden"` y aparecer en `repair_prompt`.
- Valores booleanos en campos numéricos (`"confidence": true`) no deben colarse silenciosamente como `1.0`.
- Valores fuera de `Enum` (`DecisionAction`) o `Literal` (`priority`) deben reportar el path exacto del campo fallido.
- Errores en subcampos anidados (`loc = ("items", 0, "score")`) deben formatearse como `"items.0.score"`.
- Respuestas truncadas, vacías o que devuelven un arreglo JSON `[1, 2]` cuando se espera un objeto deben producir `StructuredOutputError` con `error_type == "json_invalid"` (sin propagar `JSONDecodeError` crudo).

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_002_validate_structured_output/test_solution.py -v
```
