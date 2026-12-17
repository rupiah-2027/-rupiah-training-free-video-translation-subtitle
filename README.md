# Team rupiah: training-free subtitle translation

This repository reconstructs the Chinese-to-English and Chinese-to-Indonesian
subtitle pipelines used for the WMT26 constrained track. It translates one
SubRip cue at a time with Hy-MT2-7B. Each output cue keeps its source index
and timestamps.

The [methodology](docs/methodology.md) describes the two translation paths.
The [reproduction guide](docs/reproducibility.md) covers the historical mix,
its uncertainties, and local evaluation.

## Install and test

Use [uv](https://docs.astral.sh/uv/) and Python 3.11 or 3.12.
Run these commands from the repository root:

```bash
uv sync --locked --python 3.11
uv run --locked pytest -q
```

The tests use synthetic examples and a local HTTP server. They need no model
weights, credentials, GPU, or private datasets.

## Translate an episode

1. Put a UTF-8 Chinese subtitle file in `data/source/`, for example
   `demo_zh.srt`. An optional `demo_metadata.json` can contain a JSON object
   or an array whose first object has `album_title`, `video_title`, and
   `album_desc`.
2. Start [Hy-MT2-7B](https://huggingface.co/tencent/Hy-MT2-7B) on a GPU host.
   Run vLLM in a separate environment so it can use its own PyTorch version.

   ```bash
   uv run --no-project --python 3.11 --with vllm==0.35.0 bash scripts/serve.sh
   ```

   The server listens on `127.0.0.1:9090`. The launcher reserves a fraction
   of GPU memory for vLLM. To adjust it, set `GPU_MEMORY_UTILIZATION`.
   For tensor parallelism, set `TENSOR_PARALLEL_SIZE`.
3. In another terminal on the same host, run the translator:

   ```bash
   uv run --locked scripts/translate.py @configs/icl.args \
     --in data/source --out runs/icl --langs en id
   ```

   For `demo_zh.srt`, the command writes `demo_en.srt` and `demo_id.srt`.
   Rerunning the command skips complete files with matching timestamps and
   indices. Use a fresh output directory when changing settings. To replace
   existing translations, pass `--overwrite`.

## Compare the pipelines

Run the zero-shot baseline by setting the history window to zero:

```bash
uv run --locked scripts/translate.py @configs/zero-shot.args \
  --in data/source --out runs/zero
```

For the advanced pipeline, accept the
[CometKiwi model terms](https://huggingface.co/Unbabel/wmt22-cometkiwi-da)
and authenticate with Hugging Face on the inference host. The `neural`
extra installs COMET in the translation environment.

```bash
uv run --locked --extra neural scripts/translate.py @configs/advanced.args \
  --in data/source --out runs/advanced
```

Use `--limit 1` for one video, or `--dry-run` to check file selection
without starting inference. `COMET_GPUS=0` runs the scorer on the CPU.
For a quick advanced run without reranking, use `--n 1`.

The hybrid preset needs a local routing manifest. See
[reproducing the submission](docs/reproducibility.md#check-the-historical-submission).

## Repository layout

| Path | Responsibility |
| --- | --- |
| `configs/` | Argument files for zero-shot, ICL, advanced, and hybrid runs |
| `scripts/` | Model serving, translation, evaluation, and archive verification |
| `src/wmt26/inference/` | Batch planning, cue history, sampling, and reranking |
| `src/wmt26/prompting/` | Prompt templates, metadata, and example retrieval |
| `src/wmt26/postprocessing/` | Glossaries, terminology, post-editing, and readability checks |
| `src/wmt26/evaluation/` | Reference lookup, time alignment, and metrics |
| `src/wmt26/subtitle_io.py` | SubRip parsing and atomic writes |
| `tests/` | CPU tests, including command-line workflows |

The [Apache 2.0 license](LICENSE) covers the code. Obtain models and
subtitles separately under their respective terms. Keep private source files,
references, manifests, and generated translations out of Git. The OpenAI
Python client connects to the local vLLM endpoint by default. Only use
`--base-url` with an endpoint authorized to process the subtitles.
