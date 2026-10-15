#!/usr/bin/env bash
# Run on H200 after loading this candidate checkout. Preserve the original checkout.
set -euo pipefail
candidate_root="$(cd "$(dirname "$0")/.." && pwd)"
original_root="${WANTAN_ORIGINAL_ROOT:-$HOME/warisan_project}"
private_env="${WARISAN_ENV:-$HOME/.warisan.env}"
set -a
source "$private_env"
set +a
if [[ -z "${TAVILY_API_KEY:-}" && -f "$HOME/.tavily_key" ]]; then
  export TAVILY_API_KEY="$(cat "$HOME/.tavily_key")"
fi
if [[ -z "${ADMIN_TOKEN:-}" && -f "$HOME/.admin_token" ]]; then
  export ADMIN_TOKEN="$(cat "$HOME/.admin_token")"
fi
: "${GATEWAY_TOKEN:?Gateway secret must be configured privately}"
: "${VLLM_API_KEY:?Model secret must be configured privately}"
export CHROMA_PERSIST_DIR="${CHROMA_PERSIST_DIR:-$original_root/data/chroma_db}"
[[ "$CHROMA_PERSIST_DIR" = /* ]] || export CHROMA_PERSIST_DIR="$original_root/$CHROMA_PERSIST_DIR"
export RULES_PATH="${RULES_PATH:-$original_root/data/dbp_rules.jsonl}"
export KG_PATH="${KG_PATH:-$original_root/data/kg_triples.jsonl}"
export CACHE_PATH="$original_root/data/candidate_cache_v1.npz"
export FEEDBACK_PATH="$original_root/data/feedback.sqlite3"
# The crawler stays disabled until its integration/recovery checks pass.
export LIVE_JSONL_PATH="" WEB_AUTO_INDEX=false SEMANTIC_CACHE_ENABLED=false REQUIRE_GATEWAY_TOKEN=true
export ANSWER_VERIFICATION=true REQUEST_TIMEOUT_S=48 DBP_PROMPT_MODE=compact RETENTION_DAYS=0
cd "$candidate_root"
"$HOME/rag_env/bin/python" -c 'from api.main import create_app; print("Candidate import OK")'
mkdir -p "$HOME/.warisan/logs"
git -C "$original_root" rev-parse HEAD > "$HOME/.warisan/run/pre-candidate-revision.txt"
printf '%s\n' "$original_root" > "$HOME/.warisan/run/pre-candidate-root.txt"
# Stop only the known original API. Never adopt/stop another user's or another checkout's process.
api_pid="$(cat "$HOME/.warisan/run/api.pid")"
[[ "$api_pid" =~ ^[0-9]+$ ]] || exit 1
[[ "$(readlink -f "/proc/$api_pid/cwd")" = "$original_root" ]] || { echo 'API cwd differs: inspect before switching.' >&2; exit 1; }
kill -TERM "$api_pid"
for _ in {1..30}; do kill -0 "$api_pid" 2>/dev/null || break; sleep 1; done
kill -0 "$api_pid" 2>/dev/null && { echo 'Original API did not exit; candidate not started.' >&2; exit 1; }
nohup "$HOME/rag_env/bin/python" -m uvicorn api.main:app --host 127.0.0.1 --port 8501 --workers 1 > "$HOME/.warisan/logs/candidate-api.log" 2>&1 < /dev/null &
printf '%s\n' "$!" > "$HOME/.warisan/run/api.pid"
printf '%s\n' "$candidate_root" > "$HOME/.warisan/run/candidate-root.txt"
candidate_pid="$!"
for _ in {1..30}; do
  if curl -fsS --max-time 3 http://127.0.0.1:8501/api/health >/dev/null; then
    echo 'CANDIDATE_API_READY'; exit 0
  fi
  kill -0 "$candidate_pid" 2>/dev/null || break
  sleep 3
done
echo 'Candidate readiness failed; restoring original API.' >&2
kill -TERM "$candidate_pid" 2>/dev/null || true
sleep 3
WARISAN_ROOT="$original_root" bash "$original_root/deploy/warisan_ctl.sh" start api
exit 1
