#!/usr/bin/env bash
# Model-only one-turn runner; application retrieval and guardrails are separate.
set -euo pipefail
EXPORT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
prompt="${*:-Salam! Perkenalkan diri secara ringkas dalam Bahasa Melayu.}"
exec "$EXPORT_DIR/.llama-build/bin/llama-completion" \
  -m "$EXPORT_DIR/WATAN-AI-Q8_0.gguf" --single-turn \
  -ngl 0 -t 8 -c 4096 -n 512 --temp 0.1 \
  -sys 'Anda pembantu Bahasa Melayu. Jawab secara ringkas. Jangan reka rujukan, edisi buku atau tarikh. /no_think' \
  -p "$prompt"
