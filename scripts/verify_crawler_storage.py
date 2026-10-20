#!/usr/bin/env python3
"""Native storage recovery smoke test; never opens the configured production DB.

Uses a fresh OS temporary directory and real Chroma/SQLite. Embeddings are fixed
vectors to isolate storage ordering from model quality; no feeds are fetched.
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'warisan_pipeline'))
from api.main import ChromaRetriever, KnowledgeIndexer, Settings
from continuous_malay_crawler import StateDB


class Embeddings:
    async def aencode_many(self, texts):
        return np.array([[1., 0.] for _ in texts], dtype=np.float32)


async def verify(root):
    store = ChromaRetriever(str(root / 'chroma'), 'recovery_smoke', create=True)
    assert store.ok
    store.upsert(['old'], ['Original record'], np.array([[1., 0.]]), [{'doc_id': 'doc'}])
    rows = root / 'replacement.jsonl'
    rows.write_text(json.dumps({'id': 'new', 'text': 'Replacement record',
        'metadata': {'doc_id': 'doc'}, 'document_end': True, 'document_ids': ['new']}) + '\n')
    settings = Settings(live_jsonl_path=str(rows), live_offset_path=str(root / 'offset'))
    indexer = KnowledgeIndexer(settings, Embeddings(), store)
    original = store.upsert
    def fail(*_):
        raise OSError('injected storage failure')
    store.upsert = fail
    try:
        await indexer.ingest_once()
    except OSError:
        pass
    else:
        raise AssertionError('failure injection did not execute')
    assert store.get(ids=['old'])['ids'] == ['old']
    assert indexer._offset == 0
    store.upsert = original
    assert await indexer.ingest_once() == 1
    assert store.get(ids=['old'])['ids'] == []
    assert store.get(ids=['new'])['ids'] == ['new']
    restarted = KnowledgeIndexer(settings, Embeddings(), store)
    assert await restarted.ingest_once() == 0
    assert store.count() == 1
    import hashlib
    url='https://dbp.gov.my/test-wrapper/'
    doc_id=hashlib.sha1(url.encode()).hexdigest()[:12]
    store.upsert(['wrapper','keep-news'], ['Wrapper menu','Unrelated news'], np.array([[1.,0.],[1.,0.]]),
                 [{'doc_id':doc_id,'source_type':'dbp_document'},{'doc_id':doc_id,'source_type':'rss'}])
    withdrawals=root/'withdraw.jsonl'
    withdrawals.write_text(json.dumps({'source_url':url,'withdraw_doc_id':doc_id})+'\n')
    withdrawal_indexer=KnowledgeIndexer(Settings(live_jsonl_path=str(withdrawals),live_offset_path=str(root/'withdraw.offset')),Embeddings(),store)
    await withdrawal_indexer.ingest_once()
    assert store.get(ids=['wrapper'])['ids']==[]
    assert store.get(ids=['keep-news'])['ids']==['keep-news']
    print('DBP_WITHDRAWAL_SCOPE_OK: only the crawler-owned matching DBP document was removed')
    state = StateDB(str(root / 'queue.sqlite3'))
    state.enqueue_wiki({'Article': {'revid': 7}}, 'saved-cursor')
    state.enqueue_rss({'url': 'https://example.test/article', 'body': 'saved body'})
    state.close()
    state = StateDB(str(root / 'queue.sqlite3'))
    assert state.meta_get('wiki_rc_cursor') == 'saved-cursor'
    assert len(state.pending_wiki()) == 1 and len(state.pending_rss()) == 1
    state.ack_wiki('https://ms.wikipedia.org/wiki/Article', 6)
    assert len(state.pending_wiki()) == 1
    state.ack_wiki('https://ms.wikipedia.org/wiki/Article', 7)
    state.ack_rss('https://example.test/article')
    assert not state.pending_wiki() and not state.pending_rss()
    state.close()
    print('CRAWLER_STORAGE_RECOVERY_OK: real Chroma replacement/failure/replay and SQLite retry persistence')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='wantan-storage-smoke-') as directory:
        asyncio.run(verify(Path(directory)))
