#!/usr/bin/env bash
set -euo pipefail
set -a
source /home/akramtaha/.warisan/feedback-worker.env
set +a
unset WATAN_FEEDBACK_SQLITE
export CUDA_VISIBLE_DEVICES=""
export WATAN_VERIFIED_FEEDBACK_DIR=/home/akramtaha/.warisan/verified-feedback
export WATAN_FEEDBACK_ARTIFACT_DIR=/home/akramtaha/.warisan/feedback-artifacts
cd /home/akramtaha/wantan-production-candidate
exec /home/akramtaha/rag_env/bin/python -m deploy.feedback_worker
