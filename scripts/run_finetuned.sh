#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

adapter="${FINETUNED_ADAPTER_PATH:-}"
if [ -z "$adapter" ]; then
  adapter="$(python3 -c 'from scripts.verify_checkpoint_artifact import discover_adapter; print(discover_adapter())')"
fi
export FINETUNED_ADAPTER_PATH="$adapter"

python3 scripts/verify_checkpoint_artifact.py --adapter "$FINETUNED_ADAPTER_PATH"
command -v docker >/dev/null 2>&1 || { echo "Docker is required." >&2; exit 1; }
docker compose -f docker-compose.finetuned.yml up --build

