#!/usr/bin/env bash
set -eu
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false
# Each cycle is a fresh process: embedded Chroma must close before releasing ownership.
while true; do
  timeout --signal=TERM --kill-after=15s 90s "$PY_API" -m deploy.knowledge_worker || true
  sleep 300 & wait $!
done
