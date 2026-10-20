import asyncio
import json
import multiprocessing
import sqlite3
import types
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from api.knowledge_ownership import knowledge_lease
from api.preferences import PreferenceStore
from api.main import Settings, create_app, RetentionManager, ChatResponse, Generated
from tests.test_production_backend import Embed, Model, Retriever
from scripts.export_preferences import export


def test_exclusive_knowledge_lease(tmp_path):
    with knowledge_lease(str(tmp_path)):
        with pytest.raises(BlockingIOError):
            with knowledge_lease(str(tmp_path), blocking=False):
                pytest.fail('Competing writer admitted')
    with knowledge_lease(str(tmp_path), blocking=False):
        pass


def test_pair_vote_is_server_owned_one_time_and_reviewed(tmp_path):
    store = PreferenceStore(str(tmp_path/'feedback.db'))
    answers = [{'answer':'Answer one','model':'m','sources':[]}, {'answer':'Answer two','model':'m','sources':[]}]
    pair = store.create('Question',[],answers,'version')
    with pytest.raises(ValueError): store.vote('forged-id','A')
    with pytest.raises(ValueError): store.vote(pair['pair_id'],'fake')
    store.vote(pair['pair_id'],'B')
    with pytest.raises(ValueError): store.vote(pair['pair_id'],'A')
    path = str(tmp_path/'training.jsonl')
    assert export(str(store.path),path,set()) == 0
    assert export(str(store.path),path,{pair['pair_id']}) == 1
    assert json.loads(Path(path).read_text())['chosen'][0]['content'] == pair['options'][1]['answer']
    neither = store.create('Question',[],answers,'version')
    store.vote(neither['pair_id'],'neither')
    assert export(str(store.path),path,{neither['pair_id']}) == 0
    with store.connect() as db:
        db.execute('UPDATE preference_pairs SET created=0')
    expired = store.create('New question',[],answers,'version')
    with store.connect() as db: db.execute('UPDATE preference_pairs SET created=0 WHERE id=?',(expired['pair_id'],))
    with pytest.raises(ValueError): store.vote(expired['pair_id'],'A')


def test_expiry_respects_90_days_and_only_original_rules_permanent():
    manager = RetentionManager(Settings(retention_days=90,retention_permanent_types='dbp_rules'),None)
    assert manager.s.retention_days == 90
    assert not manager._is_permanent({'source_type':'wikipedia','permanent':False})
    assert not manager._is_permanent({'source_type':'dbp_document','permanent':False})
    assert manager._is_permanent({'source_type':'dbp_rules'})


def test_ratings_auth_and_pair_endpoints(tmp_path):
    s = Settings(gateway_token='secret',rate_limit_per_min=0, web_search_enabled=False,
        cache_path='',rules_path='',kg_path='',live_jsonl_path='', feedback_path=str(tmp_path/'f.db'))
    app=create_app(s,embedder=Embed(),llm=Model(['Alternatif.']),dbp_dense=Retriever(),general=types.SimpleNamespace(ok=False))
    headers={'X-Gateway-Token':'secret'}
    with TestClient(app) as client:
        for path in ('preferences','preference-vote'):
            assert client.post('/api/'+path,json={}).status_code==401
        for rating in ('helpful','unhelpful'):
            r=client.post('/api/feedback',headers=headers,json={'message_id':rating,'rating':rating})
            assert r.status_code==201
            assert r.json()['automatically_trained'] is False
        with sqlite3.connect(s.feedback_path) as db:
            values={json.loads(x[0])['reward'] for x in db.execute('SELECT payload FROM feedback')}
            assert values=={-1,1}
        svc=app.state.svc
        async def primary(req):
            return ChatResponse(answer='Asal.',intent='DBP_GRAMMAR_FLOW',model_used='m',retrieval_source='r',response_time_ms=1,
                contexts=[{'id':'r','snippet':'Evidence','url':'https://dbp.gov.my/test'}])
        async def validated(*args,**kwargs):
            return Generated('Alternatif.','m','r',[{'id':'r','snippet':'Evidence','url':'https://dbp.gov.my/test'}])
        svc.chat=primary;svc._validate_generated=validated
        r=client.post('/api/preferences',headers=headers,json={'question':'Bandingkan dua peraturan.'})
        assert r.status_code==200 and r.json()['available'],r.text
        pair=r.json()
        r=client.post('/api/preference-vote',headers=headers,json={'pair_id':pair['pair_id'],'choice':'A'})
        assert r.status_code==201 and r.json()['review']=='pending'
        assert client.post('/api/preference-vote',headers=headers,json={'pair_id':pair['pair_id'],'choice':'B'}).status_code==409
        async def no_evidence(req):
            return ChatResponse(answer='Clarify?',intent='clarify',model_used='none',retrieval_source='none',response_time_ms=0,insufficient_context=True)
        svc.chat=no_evidence
        assert client.post('/api/preferences',headers=headers,json={'question':'Perkhidmatan ini?'}).json()['available'] is False


def test_explicit_entities_are_not_mistaken_for_missing_history():
    from tests.test_production_backend import service
    from api.main import ChatRequest
    svc=service()
    async def retrieve(q, emb): return [], 'none', 0, False
    async def generated(*args): return Generated('Supported answer.','m','r',[],cacheable=False)
    async def validate(q,g,intent,**kwargs): return g
    svc._generate=generated;svc._validate_generated=validate
    result=asyncio.run(svc.chat(ChatRequest(question="Bandingkan 'ialah' dan 'adalah'; berikan dua contoh untuk setiap satu.")))
    assert result.intent!='clarify'


def test_presentation_fallback_changes_layout_without_new_facts():
    from api.preferences import presentation_alternative
    from api.post_processor import evidence_units
    for answer in ('Ialah hadir di hadapan frasa nama. Adalah hadir di hadapan frasa adjektif.', '- Satu fakta lengkap.\n- Dua fakta lengkap.', 'Satu fakta lengkap.'):
        alternative=presentation_alternative(answer)
        assert alternative!=answer
        assert evidence_units(alternative)==evidence_units(answer)
