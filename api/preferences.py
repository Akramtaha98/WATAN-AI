"""Server-owned preference pairs. Human choices are pending review, never facts."""
from __future__ import annotations
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time
from typing import Any

class PreferenceStore:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS preference_pairs (id TEXT PRIMARY KEY, created REAL NOT NULL, payload TEXT NOT NULL, choice TEXT, review TEXT NOT NULL DEFAULT "pending")')
        os.chmod(self.path, 0o600)

    def connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def create(self, question: str, history: list[dict], answers: list[dict], version: str) -> dict[str, Any]:
        if len(answers) != 2 or any(not a.get('answer', '').strip() for a in answers):
            raise ValueError('Two nonempty answers required')
        if answers[0]['answer'].strip() == answers[1]['answer'].strip():
            raise ValueError('Answers must differ')
        # Randomize position, so A does not always identify the primary pipeline.
        if secrets.randbelow(2):
            answers = list(reversed(answers))
        pair_id = secrets.token_urlsafe(24)
        payload = {'question':question, 'history':history, 'answers':answers, 'version':version}
        with self.connect() as db:
            db.execute('INSERT INTO preference_pairs(id,created,payload) VALUES(?,?,?)', (pair_id,time.time(),json.dumps(payload,ensure_ascii=False)))
        return {'pair_id':pair_id, 'options':[{'id':label, **a} for label,a in zip(('A','B'),answers)], 'automatically_trained':False}

    def vote(self, pair_id: str, choice: str) -> None:
        if choice not in ('A','B','neither'):
            raise ValueError('Invalid choice')
        with self.connect() as db:
            changed = db.execute('UPDATE preference_pairs SET choice=? WHERE id=? AND choice IS NULL AND created>?',
                                 (choice,pair_id,time.time()-7*86400)).rowcount
            if changed != 1:
                raise ValueError('Unknown, expired or already voted pair')


def presentation_alternative(answer: str) -> str:
    """A factual-content-preserving alternative when semantic generation fails.

    This yields style preference data, not evidence of a more correct answer.
    No truncation, new claims, translation or sentence reordering is permitted.
    """
    from api.post_processor import evidence_units
    units = evidence_units(answer)
    if not units:
        raise ValueError('Empty source answer')
    blocks: list[str] = []
    for unit in units:
        if blocks and blocks[-1].endswith((';', '؛')):
            blocks[-1] += ' ' + unit
        else:
            blocks.append(unit)
    bullets = '\n'.join('- '+unit for unit in blocks)
    candidate = bullets if bullets.strip() != answer.strip() else '\n\n'.join(units)
    if candidate.strip() == answer.strip():
        candidate = '> '+answer.replace('\n','\n> ')
    if evidence_units(candidate) != units:
        raise ValueError('Presentation changed answer units')
    return candidate
