# `#06` — Generate Embeddings with Hugging Face (`ps_006_generate_hf_embeddings`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `pytorch` (offline-first con NumPy + carga perezosa opcional) · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Implementar el algoritmo completo de extracción de embeddings de un *bi-encoder* estilo Hugging Face / DPR: **masked mean pooling** sobre `(B, T, D)` con `attention_mask` `(B, T)`, normalización L2 por filas y procesamiento por lotes (*batching*). Ejecutar todo deterministamente offline vía `EncoderBackend` sin requerir `torch` ni descargar pesos del Hub.

## ¿Qué se rompe en producción sin esto?
Un error clásico al usar modelos Transformer (`BERT` / `MiniLM` / `DPR`) es hacer `last_hidden_state.mean(dim=1)` ignorando la `attention_mask`:

```text
Batch de 2 textos (T = 4, D = 2):
  Texto A ("rag ok", 2 tokens + 2 <pad>):  attention_mask = [1, 1, 0, 0]
  last_hidden_state[0] = [[3.0, 0.0], [1.0, 4.0], [9.0, 9.0], [9.0, 9.0]]
                                                   ▲ <pad> NO vale 0 en un Transformer!
  ❌ .mean(axis=1)     : ([3,0]+[1,4]+[9,9]+[9,9]) / 4 = [5.5, 5.5]  💥 Cambia según el batch!
  ✅ Masked Mean Pool  : ([3,0]*1 + [1,4]*1 + 0 + 0) / 2 = [2.0, 2.0]  ✅ Invariante al batch!
```

Además, en producción debes:
1. Proteger el denominador con `clamp >= 1e-9` si una secuencia tiene máscara completamente en cero (evitar `0 / 0 = NaN`).
2. Usar `model.eval()` y `torch.no_grad()` en el adaptador de PyTorch para evitar *dropout* aleatorio y fugas de memoria del grafo autograd.
3. Normalizar L2 los embeddings resultantes para que `dot(u, v) == cosine(u, v)` en índices FAISS/MIPS (Paper 02: RAG).

## Contrato de Funciones y Clases (`starter.py`)

1. `mean_pool_embeddings(token_embeddings: npt.ArrayLike, attention_mask: npt.ArrayLike) -> npt.NDArray[np.float64]`
   - Recibe `token_embeddings` `(B, T, D)` (`D > 0`) y `attention_mask` `(B, T)` (valores `>= 0` finitos; acepta `np.ndarray`, listas o tensores con `.detach()`).
   - Multiplica `token_embeddings * attention_mask[:, :, None]`, suma en `axis=1` y divide entre `np.maximum(mask_sum, 1e-9)`.
   - Retorna matriz `np.float64` de forma `(B, D)`. Lanza `ValueError` si las dimensiones no coinciden o hay valores inválidos.

2. `l2_normalize_rows(matrix: npt.ArrayLike) -> npt.NDArray[np.float64]`
   - Recibe matriz 2D `(B, D)` (`D > 0`) y normaliza cada fila a norma unitaria `1.0`.
   - Filas con norma `0.0` permanecen en `0.0` (sin `NaN` ni `RuntimeWarning`).

3. `embed_texts(texts: Sequence[str], encoder: EncoderBackend | None = None, *, batch_size: int = 32, normalize: bool = True) -> npt.NDArray[np.float64]`
   - Usa `DeterministicMockEncoder()` si `encoder is None`.
   - Divide `texts` en lotes de tamaño `batch_size >= 1`, invoca `encoder.encode_batch(batch)`, aplica `mean_pool_embeddings` y, si `normalize=True`, aplica `l2_normalize_rows`.
   - Retorna matriz `(len(texts), encoder.dimension)` en `np.float64`.

4. `HuggingFaceEncoderBackend` y `load_hf_encoder(model_name_or_path, *, local_files_only=True, device="cpu")`
   - Carga perezosamente `torch` y `transformers` con `importlib.import_module` (lanzando `ImportError` con instrucción `uv sync --extra retrieval` si no están instalados).
   - Ejecuta `model.eval()` + `torch.no_grad()` con `padding=True, truncation=True, return_tensors="pt"`.

## Casos Borde que tu Código Debe Resistir
- Vectores `<pad>` con valores arbitrarios altos (`99.0`): jamás deben alterar el vector pooled del texto real.
- Invarianza al `batch_size`: codificar `"hola mundo"` solo (`batch_size=1`) vs. junto a un documento largo (`batch_size=2`) debe producir exactamente el mismo embedding.
- Máscara `attention_mask` toda en ceros (ej. string vacío `""`): retorna vector de ceros `[0.0, ...]` sin `NaN` ni `RuntimeWarning`.
- Ausencia de `torch`/`transformers` en el entorno base: todo el módulo debe importarse y pasar tests deterministas offline, y `load_hf_encoder` debe reportar claramente cómo instalar `--extra retrieval`.

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_006_generate_hf_embeddings/test_solution.py -v
```
