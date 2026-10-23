#!/usr/bin/env bash
# API-only activation, using the existing private vision service. No model/tunnel restart.
set -euo pipefail
candidate=/home/akramtaha/wantan-production-candidate
private_env=/home/akramtaha/.warisan/candidate.env
python=/home/akramtaha/rag_env/bin/python
target=${1:?Usage: activate_vision.sh REVISION}
cd "$candidate"
[[ -z "$(git status --porcelain)" ]] || { echo 'Candidate has local changes; activation refused'; exit 1; }
updater=$(mktemp /tmp/watan-vision-updater.XXXXXX)
git show "$target:deploy/apply_accuracy_patch.sh" > "$updater"
bash -n "$updater"
# Install only missing application dependencies, using the restored vLLM pip to target rag_env.
if ! "$python" -c 'from PIL import Image; import bs4' >/dev/null 2>&1; then
  /home/akramtaha/vllm_env/bin/python -m pip --python "$python" install 'Pillow>=10.4,<13' 'beautifulsoup4>=4.12,<5'
fi
"$python" - <<'PY'
import json,urllib.request
from pathlib import Path
import stat,os
keyfile=Path.home()/'.warisan/vision/api-key'
assert keyfile.is_file() and not keyfile.is_symlink()
assert stat.S_IMODE(keyfile.stat().st_mode)==0o600 and keyfile.stat().st_uid==os.getuid()
key=keyfile.read_text().strip()
req=urllib.request.Request('http://127.0.0.1:8092/v1/models',headers={'Authorization':'Bearer '+key})
with urllib.request.urlopen(req,timeout=10) as r:
    assert any(m.get('id')=='watan-vision' for m in json.load(r)['data'])
print('PRIVATE_VISION_READY')
PY
backup=$(mktemp /home/akramtaha/.warisan/vision-env-backup.XXXXXX)
cp "$private_env" "$backup";chmod 600 "$backup"
restore_env() {
  result=$?
  trap - ERR
  cp "$backup" "$private_env";chmod 600 "$private_env"
  echo 'Vision activation/check failed; restoring previous private configuration'
  WARISAN_ROOT="$candidate" WARISAN_ENV="$private_env" bash deploy/warisan_ctl.sh restart api || true
  echo "Configuration backup retained: $backup"
  exit "$result"
}
trap restore_env ERR
"$python" - <<'PY'
from pathlib import Path
import os,shlex,tempfile
path=Path.home()/'.warisan/candidate.env'
text=path.read_text()
# The last assignment wins; original shell configuration is preserved verbatim.
key=(Path.home()/'.warisan/vision/api-key').read_text().strip()
assert len(key)>=32
values={'VISION_BASE_URL':'http://127.0.0.1:8092/v1','VISION_MODEL':'watan-vision','VISION_API_KEY':key}
fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='vision-env-')
with os.fdopen(fd,'w') as f:
    f.write(text+'\n# Private vision integration\n')
    for k,v in values.items():f.write('export '+k+'='+shlex.quote(v)+'\n')
os.replace(tmp,path)
print('PRIVATE_VISION_CONFIGURED; key not displayed')
PY
bash "$updater" "$target"
set -a
. "$private_env"
set +a
"$python" scripts/evaluate-images.py --report /home/akramtaha/.warisan/vision/website-checks.json
trap - ERR
echo 'VISION_WEBSITE_BACKEND_ACTIVE; model and tunnel preserved'
