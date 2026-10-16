#!/usr/bin/env python3
"""Offline, additive recovery of archived general-knowledge chunks.

Refuses to run while the API port is open. Keeps an offline database snapshot
before writing. Never deletes documents or modifies the DBP collection.
"""
import argparse
import asyncio
import gzip
import json
import os
import shutil
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api.main import Settings, Embedder, ChromaRetriever


def restore(archive):
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1', 8501)) == 0:
            raise RuntimeError('Stop the API before offline recovery')
    rows = {}
    with gzip.open(archive, 'rt', encoding='utf-8') as handle:
        for line in handle:
            row = json.loads(line)
            if not isinstance(row.get('id'), str) or not row.get('text') or not isinstance(row.get('metadata'), dict):
                raise ValueError('Invalid archive row')
            rows[row['id']] = row
    if not rows: raise ValueError('Archive is empty')
    settings = Settings.from_env()
    source = Path(settings.chroma_persist_dir)
    size = sum(p.stat().st_size for p in source.rglob('*') if p.is_file())
    backup = Path.home()/'.warisan/backups'/time.strftime('before-archive-restore-%Y%m%d-%H%M%S')
    backup.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(backup.parent).free < size + 100_000_000:
        raise RuntimeError('Insufficient space for an offline safety snapshot')
    shutil.copytree(source, backup/'chroma_db')
    embed = Embedder(settings.embed_model, settings.rag_device, settings.rag_use_fp16)
    embed.load()
    collection = ChromaRetriever(settings.chroma_persist_dir, settings.general_collection)
    if not collection.ok: raise RuntimeError('General collection unavailable')
    before = collection.count()
    selected = list(rows.values())
    for start in range(0, len(selected), 32):
        batch = selected[start:start+32]
        embeddings = asyncio.run(embed.aencode_many([row['text'] for row in batch]))
        collection.upsert([row['id'] for row in batch], [row['text'] for row in batch], embeddings,
                          [row['metadata'] for row in batch])
    restored = collection.get(ids=list(rows), include=['metadatas'])
    assert set(restored['ids']) == set(rows), 'Recovery verification failed'
    print(json.dumps({'before':before,'archive_unique_ids':len(rows),'after':collection.count(),
                      'all_archived_ids_present':True,'offline_snapshot':str(backup)}))

if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('archive');args=parser.parse_args()
    restore(args.archive)
