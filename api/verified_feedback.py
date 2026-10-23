"""Approved correction lookup with bounded, conservative intent-equivalent matching.

Semantic matching only equates a small reviewed set of question operators; all
content tokens, numbers and negations must stay identical. No GPU is used.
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


def semantic_scope(query: str) -> tuple[str, ...] | None:
    """Fail closed outside simple function/definition questions.

    Token-overlap or embedding similarity alone cannot authorize a hot-fix.
    Quotes, constraints, numbers and names are retained; order stays significant.
    """
    text = unicodedata.normalize('NFKC', query).casefold().strip()
    text = re.sub(r"[?!.,]+$", "", text).strip()
    match = re.fullmatch(r"(?:apakah|apa|terangkan|jelaskan|nyatakan)\s+(fungsi|kegunaan|maksud|makna)\s+(.+)", text)
    if not match:
        return None
    operation, subject = match.groups()
    subject = re.sub(r"[‘’“”\"']", "", subject)
    words = tuple(re.findall(r"[^\W_]+", subject))
    if not 2 <= len(words) <= 16:
        return None
    return ('function' if operation in ('fungsi', 'kegunaan') else 'definition', *words)


def _read_record(target: Path) -> dict[str, Any] | None:
    try:
        if target.is_symlink() or target.stat().st_size > 200000 or target.stat().st_mode & 0o022:
            return None
        record = json.loads(target.read_text(encoding='utf-8'))
        if not isinstance(record, dict) or not verified_record(record):
            return None
        return record if target.stem == query_key(record['user_query']) else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


def lookup_verified_correction(query: str, directory: str | None = None) -> dict[str, Any] | None:
    directory = directory or os.environ.get('WATAN_VERIFIED_FEEDBACK_DIR', '')
    if not directory:
        return None
    root = Path(directory)
    try:
        if root.is_symlink() or not root.is_dir() or root.stat().st_mode & 0o022:
            return None
        exact = _read_record(root / f'{query_key(query)}.json')
        if exact:
            return {**exact, 'match_type': 'exact'}
        scope = semantic_scope(query)
        if scope is None:
            return None
        matches = []
        # The bounded scan fails closed when the store outgrows this index.
        import itertools
        files = list(itertools.islice(root.glob('*.json'), 501))
        if len(files) > 500:
            return None
        for path in files:
            record = _read_record(path)
            if record and semantic_scope(record['user_query']) == scope:
                matches.append(record)
        # Conflicting approved corrections require an exact query or human review.
        if matches and len({r['corrected_response'] for r in matches}) == 1:
            newest = max(matches, key=lambda r: r['reviewed_at'])
            return {**newest, 'match_type': 'semantic_intent'}
    except (OSError, ValueError, TypeError):
        pass
    return None
