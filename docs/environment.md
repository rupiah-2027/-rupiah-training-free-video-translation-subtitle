# Historical and reconstructed environments

The three available archived `uv.lock` files agree on the packages below.
A lockfile records a dependency resolution. The archive does not establish
which environment served each request or which optional packages were installed.

| Package | Archived resolution | Reconstruction |
| --- | --- | --- |
| vLLM | 0.13.0 | 0.35.0 in the separate [serving command](../README.md#translate-an-episode) |
| PyTorch | 2.9.0 | 2.15.0 with `neural` |
| OpenAI Python client | 2.44.0 | 2.54.0 |
| Transformers | 4.57.6 | 4.57.6 with `neural` |
| unbabel-comet | 2.2.7 | 2.2.7 with `neural` |
| SacreBLEU | 2.6.0 | 2.6.0 |
| srt | 3.5.3 | 3.5.3 |
| huggingface-hub | 0.36.2 | 0.36.2 with `neural` |

`uv run --locked scripts/inspect_environment.py` reports the current lock.
To compare local historical copies, add `--historical` followed by paths to
one or more `uv.lock` files. The command checks that the selected entries
agree across all supplied historical files. It prints package versions only.

## Serving configuration

Two archived launch configurations specify Hy-MT2-7B, port 9090, a context
limit of 8,192 tokens, and zero swap space. One made two CUDA devices visible
and set GPU memory utilization to 0.50. Another selected a single device and
used 0.85. Neither explicitly enabled tensor parallelism. Device visibility
alone does not establish how many GPUs performed inference. The exact GPU
models, driver versions, and per-job settings remain unconfirmed.

The current [launcher](../scripts/serve.sh) binds to loopback, defaults to
one tensor-parallel worker and 0.50 GPU memory utilization, and sets seed 0.
The archived swap setting is omitted. Run the server separately from the
client environment so the two PyTorch installations can differ. The CPU tests
exercise the client against a local test server.

## Record a new run

Save the Git commit, preset and overrides, exact [model revisions](models.md),
GPU and driver information, and `uv pip freeze` from each environment with
the private run outputs. Use a fresh output directory for each configuration.
The resume check compares timestamps and cue indices. It cannot detect a
different model or prompt for the same source video.
