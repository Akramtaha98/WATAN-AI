"""CPU-only, leased feedback queue processor. Run: python -m deploy.feedback_worker.

RAG jobs publish an exact-query verified correction. DPO jobs publish a reviewed
preference pair and a ready_for_training manifest; never invoke a shell or train
on the serving GPU. systemd restarts and safely replays interrupted jobs.
"""
from __future__ import annotations
import argparse
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.request import Request, urlopen
import uuid
from api.verified_feedback import query_key, verified_record
from deploy.import_feedback import import_votes


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.parent.is_symlink() or path.parent.stat().st_mode & 0o022 or path.is_symlink():
        raise ValueError('Artifact directory must be private and must not contain symlinks')
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.pending-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            os.fchmod(handle.fileno(), 0o600)
            json.dump(value, handle, ensure_ascii=False)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def process(payload: dict, root: Path, rag_root: Path) -> dict:
    job, review = payload['job'], payload['review']
    job_id, review_id = str(uuid.UUID(job['id'])), str(uuid.UUID(review['id']))
    if job['review_id'] != review_id or review.get('status') != 'approved' or not review.get('evidence_verified') or not review.get('reviewed_by'):
        raise ValueError('Job requires verified approved provenance')
    if job['kind'] == 'rag_hotfix':
        if not verified_record(review):
            raise ValueError('Invalid approved correction')
        rag_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if rag_root.is_symlink() or rag_root.stat().st_mode & 0o022:
            raise ValueError('RAG directory is not private')
        # Serialize workers and make replays harmless; newer approval always wins.
        with (rag_root / '.publish.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            target = rag_root / f"{query_key(review['user_query'])}.json"
            previous = json.loads(target.read_text()) if target.exists() else None
            if not previous or datetime.fromisoformat(review['reviewed_at'].replace('Z', '+00:00')) >= datetime.fromisoformat(previous['reviewed_at'].replace('Z', '+00:00')):
                atomic_json(target, review)
        return {'artifact': target.name, 'mode': 'exact_query_rag_hotfix', 'automatically_trained': False}
    if job['kind'] != 'dpo' or review.get('deployment_type') not in ('dpo', 'both') or not review.get('dataset_consent') or review.get('rating') != -1:
        raise ValueError('DPO requires a consented negative pair')
    if not review.get('evidence_urls') or not review.get('reviewed_at'):
        raise ValueError('Missing verified source provenance')
    pair = {'prompt': review['user_query'].strip(), 'chosen': review['corrected_response'].strip(), 'rejected': review['original_response'].strip()}
    if not all(pair.values()) or pair['chosen'] == pair['rejected']:
        raise ValueError('Invalid DPO preference pair')
    target = root / 'dpo' / f'{review_id}.jsonl'
    atomic_json(target, pair)  # A one-line JSON object is valid JSONL.
    atomic_json(root / 'manifests' / f'{job_id}.json', {'job_id': job_id, 'review_id': review_id,
        'state': 'ready_for_training', 'dataset': str(target), 'reviewed_by': review['reviewed_by'],
        'evidence_urls': review['evidence_urls'], 'automatically_trained': False})
    return {'artifact': target.name, 'state': 'ready_for_training', 'automatically_trained': False}


class SupabaseRPC:
    def __init__(self) -> None:
        self.url = os.environ['SUPABASE_URL'].rstrip('/')
        self.key = os.environ['SUPABASE_SERVICE_ROLE_KEY']
        if not self.url.startswith('https://'):
            raise ValueError('Supabase HTTPS URL required')

    def __call__(self, name: str, body: dict):
        req = Request(self.url + '/rest/v1/rpc/' + name, method='POST', data=json.dumps(body).encode(),
            headers={'apikey': self.key, 'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'})
        with urlopen(req, timeout=30) as response:
            data = response.read(500001)
            if len(data) > 500000:
                raise ValueError('RPC response too large')
            return json.loads(data) if data else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    root = Path(os.environ.get('WATAN_FEEDBACK_ARTIFACT_DIR', str(Path.home() / '.warisan/feedback-artifacts')))
    rag_root = Path(os.environ['WATAN_VERIFIED_FEEDBACK_DIR'])
    rpc = SupabaseRPC()
    cursor_file = root / 'import-cursor.json'
    cursor = json.loads(cursor_file.read_text()).get('rowid', 0) if cursor_file.exists() else 0
    while True:
        try:
            if path := os.environ.get('WATAN_FEEDBACK_SQLITE'):
                cursor = import_votes(path, rpc, cursor)
                atomic_json(cursor_file, {'rowid': cursor})
            payload = rpc('claim_feedback_job', {})
            if payload:
                job = payload['job']
                try:
                    result = process(payload, root, rag_root)
                    rpc('finish_feedback_job', {'p_id': job['id'], 'p_lease': job['lease_token'], 'p_success': True, 'p_result': result})
                    print(json.dumps({'event': 'FEEDBACK_JOB_READY', 'kind': job['kind'], 'automatically_trained': False}), flush=True)
                except Exception:
                    # Never send raw exceptions to logs or the DB: HTTP exceptions may carry secrets.
                    rpc('finish_feedback_job', {'p_id': job['id'], 'p_lease': job['lease_token'], 'p_success': False,
                        'p_result': {'error': 'Artifact processing failed. Inspect configuration and reviewed evidence.'}})
                    print('{"event":"FEEDBACK_JOB_RETRY","detail":"Artifact processing failed"}', flush=True)
        except Exception:
            print('{"event":"FEEDBACK_WORKER_RETRY","detail":"Storage or import unavailable"}', flush=True)
            if args.once:
                raise SystemExit(1)
        if args.once:
            return
        time.sleep(10)


if __name__ == '__main__':
    main()
