# Semana 16: Fine-Tuning Eficiente — SFT, LoRA y QLoRA (`week_16_sft_lora`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **3 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`lab_16_01_lora_from_scratch`](./lab_16_01_lora_from_scratch/) | `lab_16_01_lora_from_scratch` | `implement` | `pytorch/post-training` | `medium` | Implementar una capa `LoRALinear` en PyTorch congelando $W$ y verificando gradientes únicamente en $A$ y $B$ (`pytest` sobre tensores sintéticos). |
| [`lab_16_02_trace_sft_dataset`](./lab_16_02_trace_sft_dataset/) | `lab_16_02_trace_sft_dataset` | `implement` | `pytorch/post-training` | `medium` | Script que convierte trazas exitosas de la Unidad IV en un dataset SFT con *chat templates* y *loss masking* (enmascarando con `-100` los tokens de `system`, `user` y `tool`). |
| [`lab_16_03_qlora_training`](./lab_16_03_qlora_training/) | `lab_16_03_qlora_training` | `implement` | `pytorch/post-training` | `medium` | Pipeline reproducible de entrenamiento QLoRA (`PEFT` + `TRL` o `Unsloth`) sobre un modelo 3B–8B, evaluado contra el modelo base usando `MP10`. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_16_sft_lora -m 'not live'
```
