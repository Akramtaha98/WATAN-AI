"""CPU-only SQLite -> Supabase inbox sync; no review jobs or model changes."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.request import Request, urlopen

from deploy.import_feedback import import_votes


def checkpoint(path: Path, value: dict) -> None:
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.sync-')
    try:
        with os.fdopen(fd, 'w') as handle:
            os.fchmod(handle.fileno(), 0o600)
            json.dump(value, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def sync_once(source: Path, state: Path, rpc) -> dict:
    if not source.is_file():
        raise ValueError('Feedback database is missing')
    cursor = json.loads(state.read_text())['rowid'] if state.exists() else 0
    latest = import_votes(str(source), rpc, cursor=cursor, limit=100)
    result = {'rowid': latest, 'last_sync_unix': time.time(), 'last_batch_rows': latest-cursor}
    checkpoint(state, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    base = os.environ['SUPABASE_URL'].rstrip('/')
    if base != 'https://sgsgofrvnqrufnlxrhvk.supabase.co':
        raise ValueError('Unexpected feedback destination')
    key = os.environ['SUPABASE_SERVICE_ROLE_KEY']
    root = Path.home()/'.warisan/feedback-sync'
    root.mkdir(mode=0o700, exist_ok=True)
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise ValueError('Sync state directory must be private')
    source = Path(os.environ['WATAN_FEEDBACK_SQLITE'])

    def rpc(name: str, body: dict):
        if name != 'ingest_feedback':
            raise ValueError('Sync may only ingest pending feedback')
        req = Request(base+'/rest/v1/rpc/'+name, method='POST', data=json.dumps(body).encode(),
                      headers={'apikey': key, 'Authorization': 'Bearer '+key, 'Content-Type': 'application/json'})
        with urlopen(req, timeout=25) as response:
            response.read(1024)

    with (root/'sync.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            try:
                result = sync_once(source, root/'cursor.json', rpc)
                if args.once or result['last_batch_rows']:
                    print(json.dumps({'event': 'FEEDBACK_SYNC_OK', **result}), flush=True)
            except Exception:
                # HTTP exceptions and payloads can contain private data: never log them.
                print('{"event":"FEEDBACK_SYNC_RETRY","detail":"Check private sync configuration and storage connectivity"}', flush=True)
                if args.once:
                    raise SystemExit(1)
            if args.once:
                return
            time.sleep(10)


if __name__ == '__main__':
    main()
