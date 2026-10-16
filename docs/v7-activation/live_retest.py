"""Anonymous bounded release probes. Semantic/source review is still required."""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

BASE = 'https://warisanproject-fivfol65x-akramtaha98s-projects.vercel.app'
CASES = {
    'followup': {'question': 'Berikan dua contoh untuk setiap satu', 'history': [
        {'role': 'user', 'content': 'Apakah perbezaan ialah dengan adalah?'},
        {'role': 'assistant', 'content': 'Ialah digunakan sebelum frasa nama; adalah sebelum frasa adjektif atau frasa sendi nama.'}]},
    'passport': {'question': 'Apakah dokumen perkhidmatan ini?', 'history': [
        {'role': 'user', 'content': 'Saya bertanya tentang perkhidmatan "Permohonan Pasport Malaysia".'}]},
    'reference': {'question': "Apakah perbezaan antara 'ialah' dengan 'adalah'? Berikan rujukan."},
}

def main() -> int:
    destination = Path(sys.argv[1])
    destination.mkdir(parents=True, exist_ok=False)
    health = subprocess.run(['curl', '-fsS', '--max-time', '15', 'http://127.0.0.1:8501/api/health'], capture_output=True, text=True)
    state = json.loads(health.stdout) if health.returncode == 0 else {}
    (destination / 'health.json').write_text(json.dumps(state, indent=2))
    if state.get('prompt_version') != '2026-10-16.grounded-v7' or state.get('status') != 'ready':
        print('RELEASE_BLOCKED: running backend is not confirmed ready v7')
        return 1
    rows = []
    for name, request in CASES.items():
        request['use_cache'] = False
        request_path = destination / f'{name}-request.json'
        response_path = destination / f'{name}-response.json'
        request_path.write_text(json.dumps(request, ensure_ascii=False))
        result = subprocess.run(['curl', '--silent', '--show-error', '--max-time', '60',
            '--header', 'Content-Type: application/json', '--data-binary', '@'+str(request_path),
            '--output', str(response_path), '--write-out', '%{http_code}', BASE+'/api/chat'],
            capture_output=True, text=True, timeout=65)
        try:
            response = json.loads(response_path.read_text())
        except (OSError, ValueError):
            response = {}
        sources = response.get('sources', [])
        valid_sources = bool(sources) and all(urlsplit(s.get('url', '')).scheme == 'https'
            and bool(urlsplit(s.get('url', '')).hostname) and bool(s.get('excerpt')) for s in sources)
        row = {'case': name, 'http': result.stdout, 'curl_exit': result.returncode,
               'answered': bool(response.get('answer')) and response.get('insufficient_context') is False,
               'source_fields_valid': valid_sources, 'response': response,
               'semantic_review': 'PENDING', 'citation_support_review': 'PENDING'}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False))
    (destination / 'results.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    # Transport/shape checks cannot establish completeness or source truth.
    return 0 if all(r['http'] == '200' and r['answered'] and r['source_fields_valid'] for r in rows) else 1

if __name__ == '__main__':
    raise SystemExit(main())
