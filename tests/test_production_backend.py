import asyncio
import importlib.util
import json
import sys
import tempfile
import time
import types
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from api.main import (Settings, SemanticCache, CacheEntry, ChatRequest, Generated, Hit,
                      RagService, RuleStore, KnowledgeGraph, Intent, create_app, normalize, LLMError)

class Embed:
    async def aencode(self, _): return np.array([1., 0.], dtype=np.float32)

class Model:
    def __init__(self, replies=()): self.replies = list(replies); self.calls = []
    async def chat(self, models, messages, thinking):
        self.calls.append(messages)
        if not self.replies: raise LLMError('offline')
        return self.replies.pop(0), models[0]
    async def models(self): return ['warisan3', 'unsloth/Qwen3-14B']
    async def aclose(self): pass

class Retriever:
    ok = True
    dirty = False
    def count(self): return 42
    async def dense(self, *_): return []


def service(model=None):
    settings = Settings(web_search_enabled=False, cache_path='', rules_path='', kg_path='', live_jsonl_path='', style_repair=False)
    return RagService(settings, Embed(), model or Model(), SemanticCache(10, .92, 3600), RuleStore(''), KnowledgeGraph(''), None, None)


def test_cache_restore_preserves_age_and_sparse_slots(tmp_path):
    path = str(tmp_path / 'cache.npz')
    cache = SemanticCache(5, .92, 100)
    for key in ['old', 'keep']:
        cache.add('x', key, key, np.array([1., 0.]), answer=key, model_used='m', retrieval_source='r', contexts=[], created=time.time()-90)
    cache.invalidate('^old$', False)
    cache.save(path)
    restored = SemanticCache(5, .92, 100); restored.load(path)
    entry = restored.get_exact('x', 'keep')
    assert entry and time.time() - entry.created >= 89
    assert np.array_equal(restored._emb[entry.slot], np.array([1., 0.]))
    with patch('api.main.time.time', return_value=time.time()+20):
        assert restored.get_exact('x', 'keep') is None
    restored.clear(); restored.save(path)
    empty = SemanticCache(5, .92, 100); empty.load(path)
    assert len(empty) == 0


def test_normalization_preserves_language_distinctions():
    assert normalize('di tulis') != normalize('ditulis')
    assert normalize('Betul?') != normalize('Betul.')
    assert normalize('betul') != normalize('tidak betul')


def test_reviewed_rules_retrieve_each_part_without_general_noise():
    svc = service()
    hits, source, score, strong = asyncio.run(svc._retrieve_dbp("Semak ejaan keretapi, tanggung jawab, dan di tulis", np.array([1.,0.])))
    assert len(hits) == 3 and strong
    assert all('prpm.dbp.gov.my' in h.url for h in hits)
    assert any("'ditulis' betul" in h.text for h in hits)


def test_validation_repairs_then_rechecks_and_returns_only_supported_sources():
    model = Model(['{"supported":false,"source_ids":[]}', 'Awalan di- dirangkaikan: ditulis.', '{"supported":true,"source_ids":["r"]}'])
    svc = service(model)
    good = Hit('r', 'Awalan di- dirangkaikan: ditulis.', 'rule', 1, 'Awalan di-', 'https://prpm.dbp.gov.my/Cari1?keyword=di')
    noise = Hit('n', 'Football', 'hybrid', .9, 'Football', 'https://ms.wikipedia.org/wiki/Football')
    g = asyncio.run(svc._validate_generated('Semak ejaan di tulis', Generated('Di tulis betul.', 'm', 'r', [good.public(), noise.public()]), Intent.DBP_GRAMMAR_FLOW))
    assert g.answer.startswith('Awalan di- dirangkaikan: ditulis.')
    assert len(g.contexts) == 1 and g.contexts[0]['id'] == 'r'
    assert 'Football' not in str(model.calls)
    assert len(model.calls) == 3


def test_verifier_failure_abstains_without_citations_or_cache():
    svc = service(Model(['not json']))
    hit = Hit('r','Evidence','rule',1,'Title','https://dbp.gov.my/evidence')
    g = asyncio.run(svc._validate_generated('Soalan', Generated('Invented fact', 'm','r',[hit.public()]),Intent.DBP_GRAMMAR_FLOW))
    assert not g.cacheable and g.insufficient and not g.contexts


def test_jawi_and_unresolved_fragment_are_explicit_not_fabricated():
    svc = service()
    assert asyncio.run(svc.chat(ChatRequest(question='Tukar bahasa Melayu kepada Jawi'))).intent == 'unsupported'
    assert asyncio.run(svc.chat(ChatRequest(question='Beri dua contoh untuk setiap satu.'))).intent == 'clarify'


def test_auth_limits_health_and_feedback_storage(tmp_path):
    settings = Settings(gateway_token='test-only', rate_limit_per_min=3, web_search_enabled=False,
                        cache_path='', rules_path='', kg_path='', live_jsonl_path='', feedback_path=str(tmp_path/'feedback.db'))
    app = create_app(settings, embedder=Embed(), llm=Model(), dbp_dense=Retriever(), general=types.SimpleNamespace(ok=False))
    with TestClient(app) as client:
        assert client.get('/api/health').json()['status'] == 'ready'
        assert client.get('/api/health').json()['prompt_version'] == '2026-10-23.evidence-v1'
        assert client.post('/api/chat', json={'question':'Test'}).status_code == 401
        headers={'X-Gateway-Token':'test-only','X-Client-IP':'tester'}
        assert client.post('/api/chat', headers={**headers, 'Content-Length':'40000'}, content='x').status_code == 413
        assert client.post('/api/chat', headers=headers, json={'question':'x'*2001}).status_code == 422
        assert client.post('/api/feedback', headers=headers, json={'message_id':'test', 'rating':'helpful'}).status_code == 201
        assert client.post('/api/translate', headers=headers, json={'text':'Hai semua','target_language':'unknown'}).status_code == 422
        assert client.post('/api/chat', headers=headers, json={'question':'Question'}).status_code == 429
        assert (tmp_path/'feedback.db').exists()


def test_missing_adapter_health_is_not_ready():
    model = Model()
    async def models(): return ['unsloth/Qwen3-14B']
    model.models = models
    settings = Settings(cache_path='', rules_path='', kg_path='', live_jsonl_path='', web_search_enabled=False)
    with TestClient(create_app(settings, embedder=Embed(), llm=model, dbp_dense=Retriever(), general=types.SimpleNamespace(ok=False))) as client:
        assert client.get('/api/health').status_code == 503


def test_wikipedia_queue_survives_reopen_and_only_acks_completed_revision(tmp_path):
    # Isolate crawler orchestration from heavyweight optional NLP dependencies.
    fake = types.ModuleType('malay_rag_pipeline')
    with patch.dict(sys.modules, {'malay_rag_pipeline': fake}):
        spec = importlib.util.spec_from_file_location('production_crawler_test', Path(__file__).parents[1]/'warisan_pipeline/continuous_malay_crawler.py')
        module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module; spec.loader.exec_module(module)
    path = str(tmp_path/'queue.db')
    db = module.StateDB(path)
    db.enqueue_wiki({'Article':{'revid':7}, 'Other':{'revid':8}}, 'cursor')
    db.enqueue_rss({'url':'https://example.test/news','body':'Pending content'})
    db.close(); db = module.StateDB(path)
    assert len(db.pending_wiki()) == 2 and db.meta_get('wiki_rc_cursor') == 'cursor'
    assert db.pending_rss()[0]['body'] == 'Pending content'
    db.ack_rss('https://example.test/news')
    assert not db.pending_rss()
    db.ack_wiki('https://ms.wikipedia.org/wiki/Article', 6)
    assert len(db.pending_wiki()) == 2
    db.ack_wiki('https://ms.wikipedia.org/wiki/Article', 7)
    assert len(db.pending_wiki()) == 1
    db.close()


def test_jsonl_offset_and_old_version_are_preserved_until_replacement_succeeds(tmp_path):
    from api.main import KnowledgeIndexer
    class Col:
        ok = True
        name = 'staging'
        def __init__(self): self.fail = True; self.deleted = []
        def upsert(self, *_):
            if self.fail: raise RuntimeError('storage unavailable')
        def get(self, **_): return {'ids':['old-chunk','new-chunk']}
        def delete(self, ids): self.deleted += ids
    class Embeddings:
        async def aencode_many(self, _): return np.array([[1., 0.]])
    row={'id':'new-chunk','text':'Replacement evidence','metadata':{'doc_id':'document'},
         'document_end':True,'document_ids':['new-chunk']}
    path=tmp_path/'rows.jsonl'; path.write_text(json.dumps(row)+'\n')
    settings=Settings(live_jsonl_path=str(path), live_offset_path=str(tmp_path/'offset'))
    col=Col(); indexer=KnowledgeIndexer(settings,Embeddings(),col)
    try: asyncio.run(indexer.ingest_once())
    except RuntimeError: pass
    else: raise AssertionError('expected failed storage')
    assert indexer._offset == 0 and not col.deleted
    col.fail=False
    assert asyncio.run(indexer.ingest_once()) == 1
    assert col.deleted == ['old-chunk']
    assert int((tmp_path/'offset').read_text()) == path.stat().st_size


def test_zero_retention_disables_cleanup_instead_of_expiring_everything():
    from api.main import RetentionManager
    class Col:
        ok = True
        def get(self, **_): raise AssertionError('disabled retention must not query')
        def delete(self, _): raise AssertionError('disabled retention must not delete')
    manager = RetentionManager(Settings(retention_days=0), Col())
    assert not manager.enabled
    assert manager.prune_sync() == {'disabled':True, 'deleted':0}


def test_spelling_morphology_routes_to_dbp_without_memorizing_question():
    from api.main import route_intent
    assert route_intent("Adakah 'urus setia' dieja sebagai satu perkataan?") is Intent.DBP_GRAMMAR_FLOW
    assert route_intent("Bagaimana mengeja perkataan ini?") is Intent.DBP_GRAMMAR_FLOW


def test_only_the_trusted_dbp_collection_may_use_archive_provenance():
    from api.main import ChromaRetriever
    meta={'source':'DBP_KhidmatNasihat'}
    assert ChromaRetriever._hit('record','text',meta,.8,'dense').reference_type == 'direct'
    assert ChromaRetriever._hit('record','text',meta,.8,'dense',True).reference_type == 'dbp_archive'
    class Archive:
        async def dense(self, *_):
            return [ChromaRetriever._hit('real-id','Urus setia dieja terpisah.',meta,.8,'dense',True)]
    svc=service();svc.dbp_dense=Archive()
    hits,_,_,_=asyncio.run(svc._retrieve_dbp('Adakah urus setia dieja sebagai satu perkataan?',np.array([1.,0.])))
    assert len(hits)==1 and hits[0].reference_type=='archive_lookup'
    assert hits[0].id=='real-id' and 'keyword=urus+setia' in hits[0].url


def test_archive_reply_cannot_turn_a_quoted_wrong_question_into_a_new_rule():
    # Even an over-permissive checker must not expose the model's invented rule.
    svc = service(Model(['{"supported":true,"source_ids":["archive"]}']))
    context = Hit('archive', 'Soalan: Adakah keurussetiaan dieja terpisah?\nJawapan: - Urus setia dieja terpisah; bentuk terbitan ialah keurussetiaan.',
                  'dense', .8, 'Arkib DBP', 'https://prpm.dbp.gov.my/Cari1?keyword=urus+setia', 'archive_lookup').public()
    result = asyncio.run(svc._validate_generated('Bagaimana ejaannya?', Generated('Keurussetiaan dieja terpisah.', 'm', 'dbp_dense', [context]), Intent.DBP_GRAMMAR_FLOW))
    assert '> Urus setia dieja terpisah; bentuk terbitan ialah keurussetiaan.' in result.answer
    assert 'Keurussetiaan dieja terpisah.' not in result.answer
    assert 'Soalan:' not in result.answer


def test_function_word_comparisons_use_authoritative_grammar_retrieval():
    from api.main import route_intent
    assert route_intent('Apakah beza penggunaan dari dengan daripada?') is Intent.DBP_GRAMMAR_FLOW
    assert route_intent('Bilakah persidangan berlangsung pada tahun ini?') is Intent.GENERAL_KNOW_FLOW
