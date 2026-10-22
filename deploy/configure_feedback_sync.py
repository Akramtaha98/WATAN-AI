"""Run interactively on H200. Never pass the private key as a command argument."""
from getpass import getpass
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
from urllib.request import Request, urlopen


def write_private(path: Path, text: str) -> None:
    fd, name = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(fd, 'w') as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(text)
    os.replace(name, path)


def main() -> None:
    root = Path('/home/akramtaha/wantan-production-candidate')
    state = Path.home()/'.warisan'
    base = 'https://sgsgofrvnqrufnlxrhvk.supabase.co'
    key = getpass('Paste the Supabase legacy service_role key privately (hidden): ').strip()
    if not key or '\n' in key:
        raise SystemExit('A valid private server key is required.')
    try:
        req = Request(base+'/rest/v1/feedback_reviews?select=id&limit=1',
                      headers={'apikey': key, 'Authorization': 'Bearer '+key})
        with urlopen(req, timeout=25) as response:
            json.load(response)
    except Exception:
        raise SystemExit('Private credential validation failed. No configuration changed.')
    api_pid = (state/'run/api.pid').read_text().strip()
    api_env = dict(x.split(b'=',1) for x in Path(f'/proc/{api_pid}/environ').read_bytes().split(b'\0') if b'=' in x)
    source = Path(api_env[b'FEEDBACK_PATH'].decode())
    if not source.is_absolute():
        source = Path(os.readlink(f'/proc/{api_pid}/cwd'))/source
    if not source.is_file():
        raise SystemExit('Active feedback database was not found. No configuration changed.')
    private_config = {'SUPABASE_URL': base, 'SUPABASE_SERVICE_ROLE_KEY': key, 'WATAN_FEEDBACK_SQLITE': str(source)}
    write_private(state/'feedback-worker.env', ''.join(f'{k}={shlex.quote(v)}\n' for k,v in private_config.items()))
    config = state/'candidate.env'
    previous = config.read_text()
    services = ['vllm','api','crawler','knowledge']
    for line in previous.splitlines():
        if line.startswith(('WARISAN_SERVICES=','export WARISAN_SERVICES=')):
            services = ' '.join(shlex.split(line.split('=',1)[1])).split()
    allowed = {'vllm','api','crawler','knowledge','exam','tunnel','feedback'}
    if not services or any(s not in allowed for s in services):
        raise SystemExit('Unexpected supervisor services. Manual review required; sync not started.')
    if 'feedback' not in services:
        services.append('feedback')
    additions = {'WARISAN_SERVICES':' '.join(services), 'PAT_FEEDBACK':'deploy.feedback_sync',
                 'FEEDBACK_CMD':f'exec bash {root}/deploy/feedback_sync.sh'}
    updated = previous+'\n# CPU-only feedback inbox sync\n'+''.join(f'export {k}={shlex.quote(v)}\n' for k,v in additions.items())
    write_private(config, updated)
    env = dict(os.environ, WARISAN_ROOT=str(root), WARISAN_ENV=str(config))
    subprocess.run(['bash',str(root/'deploy/warisan_ctl.sh'),'start','feedback'],env=env,check=True)
    print('FEEDBACK_SYNC_CONFIGURED; private key not displayed; votes remain pending; no model restarted.')


if __name__ == '__main__':
    main()
