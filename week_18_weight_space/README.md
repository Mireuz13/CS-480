# Semana 18: Weight-Space Programming, Model Merging y Steering (`week_18_weight_space`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **2 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`lab_18_01_task_vectors_merge`](./lab_18_01_task_vectors_merge/) | `lab_18_01_task_vectors_merge` | `implement` | `pytorch/post-training` | `medium` | Implementar aritmética de *Task Vectors* y fusión TIES/DARE en PyTorch (y/o `mergekit`) sobre dos adaptadores LoRA. |
| [`lab_18_02_activation_steering`](./lab_18_02_activation_steering/) | `lab_18_02_activation_steering` | `implement` | `pytorch/post-training` | `medium` | Extraer un vector de dirección en el espacio de activaciones (ej. abstención/concisión) e inyectarlo mediante un *forward hook* de PyTorch en tiempo de inferencia. |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`capstone_honors_weight_space`](./capstone_honors_weight_space/) | **Honors Capstone: Multi-LoRA Merging vs. Routing Benchmark** | Entrenamiento de 2 adaptadores LoRA (coding/tools + RAG con citas), fusión en espacio de pesos y benchmark frente a router Multi-LoRA con MP10. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_18_weight_space -m 'not live'
```
