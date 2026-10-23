#!/usr/bin/env bash
set -euo pipefail
set -a
source /home/akramtaha/.warisan/feedback-worker.env
set +a
export CUDA_VISIBLE_DEVICES=""
cd /home/akramtaha/wantan-production-candidate
exec /home/akramtaha/rag_env/bin/python -m deploy.feedback_sync
