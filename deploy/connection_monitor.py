#!/usr/bin/env python3
"""Measured health and targeted recovery. Secrets stay in private files/environment."""
import argparse
import base64
import fcntl
import json
import os
import re
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch(url, headers=None):
    try:
        with HTTP.open(urllib.request.Request(url, headers=headers or {}), timeout=6) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}


def result(state, detail):
    return {'state': state, 'detail': detail}


def token_identity(config):
    try:
        token = Path(config['tunnel_token_file']).read_text().strip()
        actual = json.loads(base64.b64decode(token + '=' * (-len(token) % 4)))['t']
        return actual == config['tunnel_id']
    except Exception:
        return False


def named_processes(config):
    """Match owner, executable and the exact private token file; never print argv."""
    found = {}
    for path in Path('/proc').glob('[0-9]*'):
        try:
            if path.stat().st_uid != os.getuid():
                continue
            if (path / 'comm').read_text().strip() != 'cloudflared':
                continue
            args = (path / 'cmdline').read_bytes().decode().split('\0')
            index = args.index('--token-file')
            if str(Path(args[index+1]).resolve()) == str(Path(config['tunnel_token_file']).resolve()):
                found[int(path.name)] = args
        except (OSError, ValueError, IndexError):
            continue
    return found


def listeners():
    rows = subprocess.run(['ss', '-H', '-ltnp'], capture_output=True, text=True, timeout=5, check=True).stdout
    output = {}
    for line in rows.splitlines():
        fields = line.split()
        if len(fields) < 4:
            continue
        address = fields[3]
        if not address.startswith('127.0.0.1:'):
            continue
        for pid in re.findall(r'pid=(\d+)', line):
            output.setdefault(int(pid), []).append(address)
    return output


def tunnel_health(config, processes=None, ports=None, getter=fetch):
    if not token_identity(config):
        return result('UNKNOWN', 'configured token does not identify the expected tunnel')
    try:
        processes = named_processes(config) if processes is None else processes
        if not processes:
            return result('DOWN', 'named connector is not running')
        ports = listeners() if ports is None else ports
        observed = False
        for pid in processes:
            for address in ports.get(pid, []):
                code, data = getter('http://' + address + '/ready')
                connections = data.get('readyConnections') if isinstance(data, dict) else None
                if code == 200 and isinstance(connections, int) and not isinstance(connections, bool) and connections > 0:
                    return result('UP', f'{connections} Cloudflare connections; PID {pid}')
                if code == 503 or connections == 0:
                    observed = True
        return result('DOWN' if observed else 'UNKNOWN',
                      'no active Cloudflare connections' if observed else 'named connector readiness unavailable')
    except Exception:
        return result('UNKNOWN', 'connector inspection failed')


def api_health(url, expected, getter=fetch):
    code, data = getter(url)
    if code == 200 and isinstance(data, dict) and data.get('status') == 'ready' and data.get('model') == expected:
        return result('UP', 'readiness verified')
    if code in (401, 403):
        return result('UNKNOWN', 'health check authorization failed')
    return result('DOWN' if code == 0 or code >= 500 else 'UNKNOWN', f'health HTTP {code or "unreachable"}')


def collect(config, getter=fetch):
    key = os.environ.get('VLLM_API_KEY', '')
    if key:
        code, body = getter(config['model_url'], {'Authorization': 'Bearer ' + key})
        models = [m.get('id') for m in body.get('data', []) if isinstance(m, dict)] if isinstance(body, dict) else []
        model = result('UP', 'required adapter loaded') if code == 200 and config['model'] in models else result(
            'UNKNOWN' if code in (401, 403) else 'DOWN', 'required adapter unavailable or model check failed')
    else:
        model = result('UNKNOWN', 'model check credential missing')
    return {'tunnel': tunnel_health(config), 'api': api_health(config['api_url'], config['model'], getter),
            'model': model, 'public_bot': api_health(config['public_health_url'], config['model'], getter)}


def message(config, checks):
    labels = {'tunnel': 'Tunnel ' + config['tunnel_name'], 'api': 'Bot API', 'model': 'Model ' + config['model'],
              'public_bot': 'Public bot access'}
    icons = {'UP': '✅', 'DOWN': '❌', 'UNKNOWN': '⚠️'}
    lines = ['WANTAN AI · measured connection status']
    for name, check in checks.items():
        lines.append(f"{icons[check['state']]} {labels[name]}: {check['state']} — {check['detail']}")
    lines.append('WARP access from your Mac: not tested by this server-side monitor.')
    lines.append(datetime.now(ZoneInfo('Asia/Kuala_Lumpur')).strftime('Checked: %Y-%m-%d %H:%M:%S +08'))
    return '\n'.join(lines)


def report(config, changed_only=False):
    checks = collect(config)
    state = Path(config['state_dir']) / 'last_report.json'
    signature = {k: v['state'] for k, v in checks.items()}
    try:
        previous = json.loads(state.read_text())
    except (OSError, ValueError):
        previous = {}
    if changed_only and previous.get('states') == signature:
        return checks
    token = Path(config['telegram_token_file']).read_text().strip()
    request = urllib.request.Request('https://api.telegram.org/bot' + token + '/sendMessage',
        data=json.dumps({'chat_id': config['chat_id'], 'text': message(config, checks)}).encode(),
        headers={'Content-Type': 'application/json'}, method='POST')
    # Do not log exceptions containing a request URL: the URL contains the token.
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if not json.load(response).get('ok'):
                raise RuntimeError('delivery rejected')
    except Exception:
        raise RuntimeError('Telegram delivery failed (credentials and URL withheld)') from None
    state.write_text(json.dumps({'states': signature, 'checked': time.time()}))
    os.chmod(state, 0o600)
    print('Measured status delivered: ' + ', '.join(k + '=' + v['state'] for k, v in checks.items()), flush=True)
    return checks


def notify(config):
    try:
        report(config, changed_only=True)
    except Exception:
        # A Telegram/network outage must never prevent service recovery.
        print('Telegram notification failed; recovery continues', flush=True)


def ensure(config, roll=False):
    if not token_identity(config):
        raise RuntimeError('Tunnel identity check failed; no process changed')
    old = named_processes(config)
    health = tunnel_health(config, processes=old)
    if health['state'] == 'UP' and not roll and any('--no-autoupdate' in a for a in old.values()):
        print('Named tunnel verified UP; auto-update disabled', flush=True)
        notify(config)
        return
    notify(config)
    history = Path(config['state_dir']) / 'restart_history.json'
    try:
        recent = [t for t in json.loads(history.read_text()) if time.time() - t < 600]
    except (OSError, ValueError):
        recent = []
    if len(recent) >= 5:
        raise RuntimeError('Restart limit reached; leaving existing connectors unchanged')
    history.write_text(json.dumps(recent + [time.time()]))
    binary = Path(config['binary'])
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise RuntimeError('Configured connector executable unavailable')
    # Start a replacement first; only retire matching old processes after readiness.
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        metrics = '127.0.0.1:' + str(probe.getsockname()[1])
    args = [str(binary), 'tunnel', '--no-autoupdate', '--protocol', 'http2', '--metrics', metrics,
            'run', '--token-file', config['tunnel_token_file']]
    with open(config['connector_log'], 'a') as output:
        process = subprocess.Popen(args, stdout=output, stderr=output, stdin=subprocess.DEVNULL,
                                   start_new_session=True, close_fds=True,
                                   env={k:v for k,v in os.environ.items() if k in (
                                       'HOME','PATH','LANG','LC_ALL','TZ','TMPDIR','SSL_CERT_FILE','SSL_CERT_DIR')})
    ready = False
    for _ in range(30):
        time.sleep(2)
        if process.poll() is not None:
            break
        health = tunnel_health(config, processes={process.pid: args})
        if health['state'] == 'UP':
            ready = True
            break
    if not ready:
        if process.poll() is None:
            process.terminate()
        notify(config)
        raise RuntimeError('Replacement did not become ready; existing connectors retained')
    for pid in old:
        if pid in named_processes(config):
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    print(f'Named tunnel replacement verified; new PID {process.pid}', flush=True)
    notify(config)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['status', 'report', 'ensure-tunnel'])
    parser.add_argument('--config', required=True)
    parser.add_argument('--roll', action='store_true')
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    # The key may only be sent to the fixed loopback model endpoint.
    if config['model_url'] != 'http://127.0.0.1:8091/v1/models':
        raise SystemExit('Unexpected model endpoint; refusing to send credentials')
    state = Path(config['state_dir']); state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(state / 'monitor.lock', 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another check is running; no status inferred')
            return
        try:
            if args.action == 'status':
                print(json.dumps(collect(config)))
            elif args.action == 'report':
                report(config)
            else:
                ensure(config, args.roll)
        except Exception as error:
            # Controlled errors only; never include external request details or argv.
            print('Monitor operation failed: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__), flush=True)
            raise SystemExit(1)


if __name__ == '__main__':
    main()
