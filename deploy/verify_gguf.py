"""Run a bounded CPU load/generation check on the completed WATAN export."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import time


def main() -> None:
    out = Path('/home/akramtaha/Output')
    model = out / 'WATAN-AI-Q8_0.gguf'
    manifest_file = out / 'export-manifest.json'
    manifest = json.loads(manifest_file.read_text())
    with model.open('rb') as handle:
        assert handle.read(4) == b'GGUF', 'Invalid GGUF magic'
        handle.seek(0)
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    assert digest == manifest['sha256'], 'GGUF checksum mismatch'
    prompt = ('<|im_start|>user\nJawab satu perkataan sahaja. '
              'Pilih ejaan Bahasa Melayu yang betul: aktiviti atau aktivitii? '
              '/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n')
    command = [str(out / '.llama-build/bin/llama-completion'), '-m', str(model),
               '-ngl', '0', '-t', '8', '-c', '2048', '-n', '512', '--temp', '0',
               '--seed', '42', '--no-conversation', '--no-display-prompt', '-p', prompt]
    started = time.monotonic()
    result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    (out / 'gguf-smoke.stdout.txt').write_text(result.stdout)
    (out / 'gguf-smoke.stderr.txt').write_text(result.stderr)
    assert result.returncode == 0, f'Runtime failed: {result.stderr[-2000:]}'
    assert result.stdout.count('<think>') == result.stdout.count('</think>'), 'Truncated reasoning is not a completed answer'
    answer = re.sub(r'<think>.*?</think>', '', result.stdout, flags=re.S).strip()
    answer = re.sub(r'\[end of text\]\s*$', '', answer).strip()
    assert (re.fullmatch(r'[\s"\'“”‘’*]*aktiviti[.\s"\'“”‘’*]*', answer, re.I)
            or re.search(r'\b(?:jawapan|ejaan) yang betul ialah ["\'“”‘’*]*aktiviti\b', answer, re.I)), f'Spelling choice failed: {answer!r}'
    concise = bool(re.fullmatch(r'[\s"\'“”‘’*]*aktiviti[.\s"\'“”‘’*]*', answer, re.I))
    notes = [] if concise else ['Did not follow the one-word instruction; preserve application guardrails for user-facing answers.']
    if re.search(r'\b(?:kamus|dewan|edisi|20\d\d)\b', answer, re.I):
        notes.append('Added an unverified reference absent from the prompt; standalone model is not certified for grounded citations.')
    report = {'status': 'pass', 'scope': 'CPU load, completed generation and correct spelling choice only; not production accuracy certification',
              'answer': answer, 'seconds': round(time.monotonic() - started, 2),
              'bytes': model.stat().st_size, 'sha256': digest, 'gpu_layers': 0,
              'one_word_instruction_pass': concise, 'quality_notes': notes}
    (out / 'gguf-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    manifest.update(status='inference_smoke_verified', verification='gguf-verification.json')
    manifest_file.write_text(json.dumps(manifest, indent=2))
    print('GGUF_INFERENCE_PASS', json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
