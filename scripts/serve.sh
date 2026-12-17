#!/usr/bin/env bash
set -euo pipefail

exec vllm serve "${MODEL:-tencent/Hy-MT2-7B}" \
  --host 127.0.0.1 \
  --port "${PORT:-9090}" \
  --tensor-parallel-size "${TENSOR_PARALLEL_SIZE:-1}" \
  --max-model-len "${MAX_MODEL_LEN:-8192}" \
  --gpu-memory-utilization "${GPU_MEMORY_UTILIZATION:-0.50}" \
  --seed 0 "$@"
