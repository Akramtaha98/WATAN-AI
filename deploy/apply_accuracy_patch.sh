#!/usr/bin/env bash
# Controlled update for the existing isolated H200 candidate; no model/tunnel stop.
set -euo pipefail
candidate=/home/akramtaha/wantan-production-candidate
private_env=/home/akramtaha/.warisan/candidate.env
python=/home/akramtaha/rag_env/bin/python
run=/home/akramtaha/.warisan/run
target=9a61a9e
cd "$candidate"
[[ -r "$private_env" && -x "$python" ]] || { echo 'Private configuration/runtime unavailable'; exit 1; }
[[ -z "$(git status --porcelain)" ]] || { echo 'Candidate has local changes; no update applied'; exit 1; }
# Keep test-only dependencies outside the serving environment.
test_python="$python"
if ! "$python" -c 'import pytest' >/dev/null 2>&1; then
  check_env=/home/akramtaha/.warisan/accuracy-check-env
  "$python" -m venv --system-site-packages "$check_env"
  test_python="$check_env/bin/python"
  "$test_python" -m pip install 'pytest>=8,<10'
fi
old_revision=$(git rev-parse HEAD)
new_revision=$(git rev-parse "$target^{commit}")
if [[ "$old_revision" == "$new_revision" ]]; then
  echo 'Accuracy patch already checked out; inspect readiness before restarting again'
  curl -fsS --max-time 10 http://127.0.0.1:8501/api/health
  exit 0
fi
api_pid=$(cat "$run/api.pid")
[[ "$api_pid" =~ ^[0-9]+$ && "$(readlink -f "/proc/$api_pid/cwd")" == "$candidate" ]] || {
  echo 'API identity differs; inspect before changing services'; exit 1;
}
backup=/home/akramtaha/.warisan/backups/accuracy-$(date +%Y%m%d-%H%M%S)
mkdir -m 700 "$backup"
printf '%s\n' "$old_revision" > "$backup/revision.txt"
cp "$private_env" "$backup/candidate.env"
chmod 600 "$backup/"*
api_stopped=0
rollback() {
  code=$?
  trap - ERR
  echo 'Update failed; restoring previous API revision'
  if [[ "$api_stopped" == 1 ]]; then
    WARISAN_ROOT="$candidate" WARISAN_ENV="$private_env" bash deploy/warisan_ctl.sh stop api || true
  fi
  git checkout --detach "$old_revision"
  if [[ "$api_stopped" == 1 ]]; then
    WARISAN_ROOT="$candidate" WARISAN_ENV="$private_env" bash deploy/warisan_ctl.sh start api || {
      echo 'Previous API failed to start; manual recovery required'; exit 1;
    }
  fi
  exit "$code"
}
trap rollback ERR
git checkout --detach "$new_revision"
serving_site=$("$python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
PYTHONPATH="$serving_site${PYTHONPATH:+:$PYTHONPATH}" "$test_python" -m pytest -q tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py
# Mark a manual API stop so its watchdog cannot race the update.
api_stopped=1
WARISAN_ROOT="$candidate" WARISAN_ENV="$private_env" bash deploy/warisan_ctl.sh stop api
if kill -0 "$api_pid" 2>/dev/null; then
  echo 'Old API did not exit; refusing a second API process'
  false
fi
WARISAN_ROOT="$candidate" WARISAN_ENV="$private_env" bash deploy/warisan_ctl.sh start api
"$python" - <<'PY'
import ast, json, urllib.request
from pathlib import Path
# Read the version without importing the app in this unauthenticated probe process.
module=ast.parse(Path('api/main.py').read_text())
PROMPT_VERSION=next(ast.literal_eval(node.value) for node in module.body
                    if isinstance(node, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id=='PROMPT_VERSION' for t in node.targets))
with urllib.request.urlopen('http://127.0.0.1:8501/api/health',timeout=10) as response:
    health=json.load(response)
assert health['status']=='ready' and health['model']=='warisan3', health
assert health['records'] > 0, health
print('API_READY',PROMPT_VERSION,'DBP records',health['records'])
PY
trap - ERR
echo 'ACCURACY_PATCH_ACTIVE; existing model, tunnel and private environment preserved'
