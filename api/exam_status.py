"""Read-only aggregate examiner health; never expose questions, answers or paths."""
from __future__ import annotations
from pathlib import Path
import sqlite3
import time

def exam_summary(root: str, build: str) -> dict:
    path=Path(root)/'exam.sqlite3'
    if not path.is_file():return {'status':'no_results','scope':'automated_screens_not_accuracy'}
    try:
        with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=1) as db:
            latest=db.execute('SELECT MAX(created) FROM results WHERE build=?',(build,)).fetchone()[0]
            counts=dict(db.execute('SELECT outcome,count(*) FROM results WHERE build=? AND created>? GROUP BY outcome',(build,time.time()-86400)))
        age=max(0,round(time.time()-latest)) if latest else None
        return {'status':'recent' if age is not None and age<2400 else 'stale', 'last_result_age_s':age,
                'last_24h_counts':counts,'scope':'automated_screens_not_accuracy'}
    except (OSError,sqlite3.Error):
        return {'status':'unavailable','scope':'automated_screens_not_accuracy'}
