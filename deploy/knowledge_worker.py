"""One CPU-only ingest/expiry cycle while API is stopped; exits before releasing lease.
Run through warisan_ctl.sh's knowledge supervisor, never beside an unpatched API.
"""
from __future__ import annotations
import asyncio
import dataclasses
import json
import os
from api.knowledge_ownership import knowledge_lease

async def cycle() -> None:
    from api.main import Settings, Embedder, ChromaRetriever, KnowledgeIndexer, RetentionManager
    s = dataclasses.replace(Settings.from_env(), rag_device='cpu', rag_use_fp16=False)
    col = ChromaRetriever(s.chroma_persist_dir, s.general_collection, False, True)
    if not col.ok:
        raise RuntimeError('Chroma unavailable')
    emb = Embedder(s.embed_model, 'cpu', False)
    await asyncio.to_thread(emb.load)
    indexer = KnowledgeIndexer(s, emb, col)
    count = await indexer.ingest_once()
    report = await RetentionManager(s, col).run_once()
    print(json.dumps({'event':'OFFLINE_KNOWLEDGE_CYCLE', 'ingested':count, 'retention':report}), flush=True)

if __name__ == '__main__':
    from api.main import Settings
    try:
        with knowledge_lease(Settings.from_env().chroma_persist_dir, blocking=False):
            asyncio.run(cycle())
    except BlockingIOError:
        print('{"event":"KNOWLEDGE_API_OWNS_STORE"}', flush=True)
