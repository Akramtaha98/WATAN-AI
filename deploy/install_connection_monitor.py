#!/usr/bin/env python3
"""Preserve the existing private destination and schedule; replace only its scripts."""
import base64
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path


def main():
    home = Path('/home/akramtaha')
    root = Path(__file__).resolve().parents[1]
    trash = home / 'trash'
    reporter = trash / 'telegram_report.sh'
    text = reporter.read_text()
    match = re.search(r'[\"\']chat_id[\"\']\s*:\s*(-?\d+)', text)
    state = home / '.warisan' / 'connection-monitor'
    existing = state / 'config.json'
    if match:
        chat_id = int(match.group(1))
    elif existing.is_file():
        chat_id = json.loads(existing.read_text())['chat_id']
    else:
        raise SystemExit('Existing Telegram destination could not be identified; nothing changed')
    expected = 'c39073a6-6989-499c-9dc0-ba1d4238a629'
    token_file = trash / '.cloudflared-token'
    token = token_file.read_text().strip()
    if json.loads(base64.b64decode(token + '=' * (-len(token) % 4))).get('t') != expected:
        raise SystemExit('Token does not identify warisan-jupyter; nothing changed')
    assert os.access(trash / 'cloudflared', os.X_OK)
    assert (trash / '.telegram-bot-token').read_text().strip()
    backup = home / '.warisan' / 'backups' / ('connection-monitor-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    backup.mkdir(parents=True, mode=0o700)
    for name in ['telegram_report.sh', 'auto_revive.sh']:
        shutil.copy2(trash / name, backup / name)
        os.chmod(backup / name, 0o600)
    cron = subprocess.run(['crontab','-l'], capture_output=True, text=True, check=True).stdout
    (backup / 'crontab.txt').write_text(cron); os.chmod(backup / 'crontab.txt', 0o600)
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    config = dict(tunnel_id=expected, tunnel_name='warisan-jupyter', tunnel_token_file=str(token_file),
        binary=str(trash / 'cloudflared'), connector_log=str(trash / 'cf_tunnel_permanent.log'),
        state_dir=str(state), telegram_token_file=str(trash / '.telegram-bot-token'), chat_id=chat_id,
        api_url='http://127.0.0.1:8501/api/health', model_url='http://127.0.0.1:8091/v1/models', model='warisan3',
        public_health_url='https://nine-contractors-airlines-determined.trycloudflare.com/api/health')
    existing.write_text(json.dumps(config, indent=2)); os.chmod(existing, 0o600)
    for name,action,lock in [('telegram_report.sh','report','.telegram-report.lock'),('auto_revive.sh','ensure-tunnel','.auto_revive.lock')]:
        wrapper = f'''#!/bin/bash
set -eu
umask 077
export PATH=/usr/local/bin:/usr/bin:/bin
exec 9>{trash / lock}
flock -n 9 || exit 0
set -a
source {home / '.warisan.env'}
set +a
exec /usr/bin/python3 {root / 'deploy/connection_monitor.py'} {action} --config {existing}
'''
        temporary = trash / (name + '.new')
        temporary.write_text(wrapper); os.chmod(temporary, 0o700)
        subprocess.run(['bash','-n',str(temporary)],check=True)
        temporary.replace(trash / name)
    print('MONITOR_INSTALLED: existing destination and cron schedule preserved; private backup=' + str(backup))


if __name__ == '__main__':
    main()
