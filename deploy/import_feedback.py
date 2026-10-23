"""Idempotently bridge existing H200 SQLite votes into the Supabase review inbox.

No user correction becomes evidence. Existing feedback stays pending. No consent
for training is inferred. Never prints content, credentials or user identifiers.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Callable


def import_votes(path: str, rpc: Callable, cursor: int = 0, limit: int = 100) -> int:
    source = Path(path).resolve()
    if not source.exists():
        return cursor
    # Keep identity stable across directory moves: message_id is already unique.
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=5) as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='feedback' AND type='table'").fetchone()
        if not exists:
            return cursor
        rows = db.execute('SELECT rowid,message_id,payload FROM feedback WHERE rowid>? ORDER BY rowid LIMIT ?', (cursor, limit)).fetchall()
    for rowid, message_id, payload in rows:
        item = json.loads(payload)
        if not item.get('question', '').strip() or not item.get('answer', '').strip():
            cursor = rowid
            continue
        rpc('ingest_feedback', {'p_external_id': 'h200:' + hashlib.sha256(message_id.encode()).hexdigest(),
            'p_query': item['question'], 'p_response': item['answer'],
            'p_rating': 1 if item['rating'] == 'helpful' else -1,
            'p_comment': item.get('user_comment', ''), 'p_correction': item.get('correction', '')})
        cursor = rowid
    return cursor
