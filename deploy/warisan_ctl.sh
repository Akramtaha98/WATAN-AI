#!/usr/bin/env bash
# warisan_ctl.sh - start / stop / monitor the Warisan services WITHOUT root, systemd, cron or tmux.
#
#   ./warisan_ctl.sh start [vllm|api|tunnel|crawler|all]
#   ./warisan_ctl.sh stop|restart [svc|all]
#   ./warisan_ctl.sh status
#   ./warisan_ctl.sh logs <svc> [lines]
#   ./warisan_ctl.sh watchdog         # supervisor loop: restarts dead/unhealthy services (run it once, in the background)
#   ./warisan_ctl.sh watchdog-bg      # same, detached with nohup   (watchdog-stop to end it)
#
# Configuration comes from ~/.warisan.env (chmod 600, NEVER committed; see deploy/env.example).
# vLLM and the API bind to 127.0.0.1 only; the public side is the Cloudflare tunnel -> API port.
set -u

# HOME may be unset in some terminals (e.g. JupyterLab); derive it safely.
if [ -z "${HOME:-}" ]; then
  HOME="$(getent passwd "$(id -u)" 2>/dev/null | cut -d: -f6)"
  [ -n "$HOME" ] || HOME="/home/$(id -un)"
fi
export HOME

ROOT="${WARISAN_ROOT:-$HOME/warisan_project}"
ENV_FILE="${WARISAN_ENV:-$HOME/.warisan.env}"
STATE="${WARISAN_STATE:-$HOME/.warisan}"
RUN="$STATE/run"; LOGS="$STATE/logs"
mkdir -p "$RUN" "$LOGS"

load_env() {
  if [ -f "$ENV_FILE" ]; then
    local perm; perm=$(stat -c %a "$ENV_FILE" 2>/dev/null || echo 600)
    case "$perm" in 600|400) ;; *) echo "WARN: $ENV_FILE is mode $perm - run: chmod 600 $ENV_FILE" >&2 ;; esac
    set -a; . "$ENV_FILE"; set +a
  fi
  # fall back to the secret files already used on this server (never printed)
  [ -z "${TAVILY_API_KEY:-}" ] && [ -f "$HOME/.tavily_key" ] && TAVILY_API_KEY="$(cat "$HOME/.tavily_key")"
  [ -z "${ADMIN_TOKEN:-}" ]    && [ -f "$HOME/.admin_token" ] && ADMIN_TOKEN="$(cat "$HOME/.admin_token")"
  export TAVILY_API_KEY="${TAVILY_API_KEY:-}" ADMIN_TOKEN="${ADMIN_TOKEN:-}"

  VLLM_HOST="${VLLM_HOST:-127.0.0.1}"; VLLM_PORT="${VLLM_PORT:-8091}"
  VLLM_MODEL="${VLLM_MODEL:-unsloth/Qwen3-14B}"; VLLM_GPU_UTIL="${VLLM_GPU_UTIL:-0.35}"; VLLM_MAX_LEN="${VLLM_MAX_LEN:-8192}"
  API_HOST="${API_HOST:-127.0.0.1}"; API_PORT="${API_PORT:-8501}"
  PY_API="${PY_API:-$HOME/rag_env/bin/python}"
  CLOUDFLARED_BIN="${CLOUDFLARED_BIN:-$(command -v cloudflared || ls "$HOME/cloudflared" "$HOME/trash/cloudflared" 2>/dev/null | head -1)}"
  TUNNEL_TOKEN_FILE="${TUNNEL_TOKEN_FILE:-$HOME/trash/.cloudflared-token}"
  # services the watchdog keeps alive (crawler is opt-in: CRAWLER_ENABLED=1)
  SERVICES="vllm api"
  [ -n "$CLOUDFLARED_BIN" ] && [ -f "$TUNNEL_TOKEN_FILE" ] && SERVICES="$SERVICES tunnel"
  [ "${CRAWLER_ENABLED:-0}" = "1" ] && SERVICES="$SERVICES crawler knowledge"
  SERVICES="${WARISAN_SERVICES:-$SERVICES}"
  [ "${EXAM_ENABLED:-0}" = "1" ] && [[ " $SERVICES " != *" exam "* ]] && SERVICES="$SERVICES exam"
  export REQUIRE_GATEWAY_TOKEN=true
  export WEB_AUTO_INDEX=false
  export SEMANTIC_CACHE_ENABLED=false
  export REQUEST_TIMEOUT_S=48
  export FEEDBACK_PATH="${FEEDBACK_PATH:-$ROOT/data/feedback.sqlite3}"

  # environment the API process sees
  export VLLM_BASE_URL="${VLLM_BASE_URL:-http://127.0.0.1:$VLLM_PORT/v1}"
  export CHROMA_PERSIST_DIR="${CHROMA_PERSIST_DIR:-$ROOT/data/chroma_db}"
  export DBP_COLLECTION="${DBP_COLLECTION:-dbp_khidmatnasihat_bge_m3_atomic}"
  export RAG_DEVICE="${RAG_DEVICE:-cuda}" RAG_USE_FP16="${RAG_USE_FP16:-true}" TOKENIZERS_PARALLELISM=false
  export DBP_PROMPT_MODE="${DBP_PROMPT_MODE:-compact}" WEB_REQUIRE_MALAY="${WEB_REQUIRE_MALAY:-true}"
}

# ---------- helpers ------------------------------------------------------
log()  { echo "$(date '+%F %T') $*" | tee -a "$LOGS/watchdog.log" >&2; }
pidf() { echo "$RUN/$1.pid"; }
pat()  { local up ov; up=$(echo "$1" | tr a-z A-Z); ov="PAT_$up"; [ -n "${!ov:-}" ] && { echo "${!ov}"; return; }
         case "$1" in vllm) echo 'vllm serve';; api) echo 'uvicorn api.main:app';; tunnel) echo 'cloudflared tunnel.* run';;
                       crawler) echo 'continuous_malay_crawler';; knowledge) echo 'knowledge_supervisor.sh';; exam) echo 'scripts.continuous_exam.*--continuous';; esac; }

alive() {                                  # pidfile -> live process whose command line matches the service
  local p; p=$(cat "$(pidf "$1")" 2>/dev/null) || return 1
  [ -n "$p" ] && kill -0 "$p" 2>/dev/null && ps -p "$p" -o args= 2>/dev/null | grep -Eq "$(pat "$1")"
}
adopt() {                                  # a process started by hand (e.g. from a notebook cell): take it over
  alive "$1" && return 0
  local p; p=$(pgrep -u "$(id -u)" -f "$(pat "$1")" | head -1)
  [ -n "$p" ] && echo "$p" >"$(pidf "$1")" && return 0
  return 1
}
healthy() {
  case "$1" in
    vllm) curl -fsS -m 5 ${VLLM_API_KEY:+-H @<(printf "Authorization: Bearer %s" "$VLLM_API_KEY")} "http://127.0.0.1:$VLLM_PORT/v1/models" >/dev/null 2>&1 ;;
    api)  curl -fsS -m 8 "http://127.0.0.1:$API_PORT/api/health" >/dev/null 2>&1 ;;
    *)    alive "$1" ;;
  esac
}
rotate() { local f=$1; [ -f "$f" ] && [ "$(stat -c %s "$f")" -gt 52428800 ] && { mv -f "$f.1" "$f.2" 2>/dev/null; mv -f "$f" "$f.1"; } || true; }

kill_tree() {                              # SIGTERM a process and its descendants
  local p=$1 c; for c in $(pgrep -P "$p" 2>/dev/null); do kill_tree "$c"; done; kill -TERM "$p" 2>/dev/null || true
}

spawn() {                                  # spawn <name> <command string>; detached, logged, pidfile written
  local name=$1; shift; local log="$LOGS/$name.log"; rotate "$log"
  cd "$ROOT" || return 1
  setsid nohup bash -c "$*" >>"$log" 2>&1 9>&- &       # children must not retain the watchdog's flock
  echo $! >"$(pidf "$name")"
}

cmd_for() {
  local up; up=$(echo "$1" | tr a-z A-Z); local ov="${up}_CMD"
  [ -n "${!ov:-}" ] && { echo "${!ov}"; return; }                       # explicit override (tests / custom setups)
  case "$1" in
    vllm)
      local model_root="${VLLM_MODEL_ROOT:-$ROOT}"
      local r=16 ad="$model_root/qwen_dbp_v3/adapter/adapter_config.json"
      [ -f "$ad" ] && r=$("$PY_API" -c "import json,sys;print(max(json.load(open(sys.argv[1]))['r'],16))" "$ad" 2>/dev/null || echo 16)
      echo "LD_LIBRARY_PATH=$HOME/libcuda_link:\${LD_LIBRARY_PATH:-} PATH=$HOME/vllm_env/bin:\$PATH VLLM_USE_FLASHINFER_SAMPLER=0 \
exec $HOME/vllm_env/bin/vllm serve $VLLM_MODEL --host $VLLM_HOST --port $VLLM_PORT \
--enable-lora --max-lora-rank $r --max-loras 2 \
--lora-modules warisan=$model_root/qwen_dbp_v2/adapter warisan3=$model_root/qwen_dbp_v3/adapter \
--gpu-memory-utilization $VLLM_GPU_UTIL --max-model-len $VLLM_MAX_LEN" ;;
    api)     [ -n "${GATEWAY_TOKEN:-}" ] || { echo "GATEWAY_TOKEN is required" >&2; return 1; }; echo "exec $PY_API -m uvicorn api.main:app --host $API_HOST --port $API_PORT --workers 1 --proxy-headers" ;;
    tunnel)  echo "exec $CLOUDFLARED_BIN tunnel --protocol http2 run --token-file $TUNNEL_TOKEN_FILE" ;;
    crawler) echo "exec $PY_API $ROOT/warisan_pipeline/continuous_malay_crawler.py" ;;
    knowledge) echo "export PY_API=$PY_API; exec bash $ROOT/deploy/knowledge_supervisor.sh" ;;
    exam) echo "export PY_API=$PY_API; exec bash $ROOT/deploy/exam_supervisor.sh" ;;
  esac
}

wait_ready() {                             # wait_ready <svc> <seconds>
  local i; for ((i=0;i<$2;i+=3)); do healthy "$1" && return 0; alive "$1" || return 1; sleep 3; done; return 1
}

start_one() {
  local s=$1; rm -f "$RUN/$s.stopped"
  if adopt "$s" && healthy "$s"; then echo "$s: already running (pid $(cat "$(pidf "$s")"))"; return 0; fi
  if [ "$s" = vllm ] && pgrep -u "$(id -u)" -f 'vllm serve' >/dev/null && ! alive vllm; then
    echo "vllm: another vllm process exists but is not healthy; stop it first ($0 stop vllm)" >&2; return 1; fi
  if [ "$s" = api ] && [ ! -d "$ROOT/api" ] && [ -z "${API_CMD:-}" ]; then echo "api: $ROOT/api not found" >&2; return 1; fi
  echo "$s: starting ..."
  local command; command=$(cmd_for "$s") || return 1
  spawn "$s" "$command"
  local t=180; [ "$s" = vllm ] && t=900
  if wait_ready "$s" "$t"; then echo "$s: ready"; else echo "$s: NOT ready - see: $0 logs $s" >&2; return 1; fi
}

stop_one() {                               # stop_one <svc> [internal]; a manual stop leaves a flag so the watchdog does not undo it
  local s=$1; [ "${2:-}" = internal ] || touch "$RUN/$s.stopped"
  adopt "$s" || { echo "$s: not running"; return 0; }
  local p; p=$(cat "$(pidf "$s")"); kill_tree "$p"
  local i; for ((i=0;i<45;i++)); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
  if kill -0 "$p" 2>/dev/null; then kill -KILL "$p" 2>/dev/null; pkill -KILL -P "$p" 2>/dev/null; fi
  rm -f "$(pidf "$s")"; echo "$s: stopped"
}

targets() { if [ "${1:-all}" = all ]; then echo "$SERVICES"; else echo "$1"; fi; }

status() {
  local s st; printf '%-9s %-9s %-8s\n' SERVICE STATE PID
  for s in vllm api tunnel crawler knowledge exam; do
    adopt "$s" >/dev/null 2>&1
    if alive "$s"; then healthy "$s" && st=healthy || st=UNHEALTHY; else st=down; fi
    printf '%-9s %-9s %-8s\n' "$s" "$st" "$(cat "$(pidf "$s")" 2>/dev/null || echo -)"
  done
}

watchdog() {
  exec 9>"$RUN/watchdog.lock"; flock -n 9 || { echo "watchdog already running"; exit 0; }
  echo $$ >"$RUN/watchdog.pid"
  log "watchdog started (services: $SERVICES)"
  declare -A bad stamps
  local every="${WATCHDOG_INTERVAL:-30}"
  while true; do
    load_env
    for s in $SERVICES; do
      [ -f "$RUN/$s.stopped" ] && continue                      # deliberately stopped: leave it alone
      adopt "$s" >/dev/null 2>&1
      if alive "$s" && healthy "$s"; then bad[$s]=0; continue; fi
      bad[$s]=$(( ${bad[$s]:-0} + 1 ))
      alive "$s" || bad[$s]=3                                   # dead: no need to wait for 3 failed probes
      [ "${bad[$s]}" -lt 3 ] && continue
      local now; now=$(date +%s); local recent=""
      for t in ${stamps[$s]:-}; do [ $((now - t)) -lt 600 ] && recent="$recent $t"; done
      if [ "$(echo $recent | wc -w)" -ge 5 ]; then log "$s: 5 restarts in 10 min - pausing restarts for this cycle"; continue; fi
      log "$s: down/unhealthy -> restart"
      stop_one "$s" internal >/dev/null 2>&1; start_one "$s" >>"$LOGS/watchdog.log" 2>&1 && log "$s: back up" || log "$s: restart failed"
      stamps[$s]="$recent $now"; bad[$s]=0
    done
    sleep "$every"
  done
}

main() {
  load_env
  local c="${1:-status}"; shift || true
  case "$c" in
    start)   for s in $(targets "${1:-all}"); do start_one "$s"; done ;;
    stop)    for s in $(targets "${1:-all}" | tr ' ' '\n' | tac); do stop_one "$s"; done ;;
    restart) for s in $(targets "${1:-all}" | tr ' ' '\n' | tac); do stop_one "$s"; done; for s in $(targets "${1:-all}"); do start_one "$s"; done ;;
    status)  status ;;
    logs)    tail -n "${2:-60}" "$LOGS/${1:?service}.log" ;;
    watchdog) watchdog ;;
    watchdog-stop) kill "$(cat "$RUN/watchdog.pid" 2>/dev/null)" 2>/dev/null && echo "watchdog stopped" || echo "watchdog not running" ;;
    watchdog-bg) setsid nohup bash "$0" watchdog >>"$LOGS/watchdog.out" 2>&1 & echo "watchdog started (pid $!)" ;;
    *) sed -n '2,12p' "$0"; exit 2 ;;
  esac
}
main "$@"
