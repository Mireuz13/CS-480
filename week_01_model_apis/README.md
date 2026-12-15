# Semana 1: Model APIs, Tokenización y Streaming (`week_01_model_apis`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_001_parse_model_json`](./ps_001_parse_model_json/) | `#01` | `implement` | `stdlib` | `easy` | Get the JSON Out of a Model's Reply (implement | stdlib | easy) |
| [`ps_002_validate_structured_output`](./ps_002_validate_structured_output/) | `#02` | `implement` | `stdlib` | `easy` | Validate LLM Structured Output (implement | stdlib | easy) |
| [`ps_060_first_model_call`](./ps_060_first_model_call/) | `#60` | `implement` | `live` *(live+mock)* | `easy` | Make Your First Model Call (implement | live | easy) |
| [`ps_064_price_a_call`](./ps_064_price_a_call/) | `#64` | `implement` | `stdlib` | `easy` | Price a Call (implement | stdlib | easy) |
| [`ps_012_tokenizer_roundtrip`](./ps_012_tokenizer_roundtrip/) | `#12` | `implement` | `transformers` | `easy` | Round-Trip Text Through a Tokenizer (implement | transformers | easy) |
| [`ps_014_format_chat_template`](./ps_014_format_chat_template/) | `#14` | `implement` | `transformers` | `medium` | Format a Conversation With a Chat Template (implement | transformers | medium) |
| [`ps_066_sample_next_token`](./ps_066_sample_next_token/) | `#66` | `implement` | `stdlib` | `medium` | Sample the Next Token (implement | stdlib | medium) |
| [`ps_003_retry_failed_model_call`](./ps_003_retry_failed_model_call/) | `#03` | `implement` | `stdlib` | `easy` | Retry a Failed Model Call (implement | stdlib | easy) |
| [`ps_038_batch_calls_rate_limit`](./ps_038_batch_calls_rate_limit/) | `#38` | `implement` | `agent` | `medium` | Batch Calls Without Tripping the Rate Limit (implement | agent | medium) |
| [`ps_065_assemble_stream_reply`](./ps_065_assemble_stream_reply/) | `#65` | `implement` | `stdlib` | `medium` | Assemble a Reply From a Stream (implement | stdlib | medium) |
| [`ps_036_parse_stream_json`](./ps_036_parse_stream_json/) | `#36` | `implement` | `stdlib` | `medium` | Parse JSON From a Stream (implement | stdlib | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp01_model_client`](./mp01_model_client/) | **MP1 (Proyecto 08): Build a Model Client** | 27 pasos · ~2h · Historial, continuación de respuestas truncadas, JSON validado, streaming, retries y cálculo de costo. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_01_model_apis -m 'not live'
```
