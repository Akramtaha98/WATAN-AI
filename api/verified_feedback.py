"""Exact-query retrieval of administrator-verified corrections; no GPU or training.

A dedicated worker publishes owner-private atomic records. These are not semantic
matches: a correction for one query must never overwrite a related category.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import unicodedata
from typing import Any


def query_key(query: str) -> str:
    normalized = ' '.join(unicodedata.normalize('NFKC', query).casefold().split())
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def verified_record(record: dict[str, Any]) -> bool:
    urls = record.get('evidence_urls')
    return bool(
        record.get('status') == 'approved' and record.get('evidence_verified') is True
        and record.get('reviewed_by') and record.get('reviewed_at')
        and record.get('deployment_type') in ('rag_hotfix', 'both')
        and isinstance(record.get('user_query'), str) and record['user_query'].strip()
        and isinstance(record.get('corrected_response'), str)
        and 3 <= len(record['corrected_response'].strip()) <= 32000
        and not re.search(r'<\s*/?\s*(think|analysis|script)\b', record['corrected_response'], re.I)
        and isinstance(urls, list) and 0 < len(urls) <= 20
        and all(isinstance(url, str) and re.fullmatch(r'https://[^ /]+/[^\s]*', url) for url in urls)
    )


def lookup_verified_correction(query: str, directory: str | None = None) -> dict[str, Any] | None:
    directory = directory or os.environ.get('WATAN_VERIFIED_FEEDBACK_DIR', '')
    if not directory:
        return None
    root = Path(directory)
    target = root / f'{query_key(query)}.json'
    try:
        # Refuse links and group/world-writable correction stores.
        if root.is_symlink() or root.stat().st_mode & 0o022 or target.is_symlink():
            return None
        if target.stat().st_size > 200000 or target.stat().st_mode & 0o022:
            return None
        record = json.loads(target.read_text(encoding='utf-8'))
        if not isinstance(record, dict) or not verified_record(record):
            return None
        return record if query_key(record['user_query']) == query_key(query) else None
    except (OSError, ValueError, TypeError, KeyError):
        return None
