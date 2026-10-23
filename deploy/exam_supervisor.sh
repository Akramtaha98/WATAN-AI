#!/usr/bin/env bash
set -eu
exec "$PY_API" -m scripts.continuous_exam --continuous \
  --url "${EXAM_URL:-https://warisanproject-6eenp3xyd-akramtaha98s-projects.vercel.app}" \
  --output "${EXAM_OUTPUT:-$HOME/.warisan/exam}" --interval "${EXAM_INTERVAL:-300}"
