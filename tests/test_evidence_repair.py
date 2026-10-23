"""Regression controls for the 2026-10-23 deployment repair."""
import asyncio
import json
import time
import types
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from api.main import Settings, ChatRequest, create_app, LLMError, Intent
from api.query_contextualizer import requires_context
from api.provided_context import passage_task
from api.post_processor import strip_unverified_references, has_unverified_references, reviewed_rule_answer
from api.source_policy import source_matches_query
from api.grounding import reviewed_rules
from api.language_assistance import lexical_attestation_note
from api.output_policy import clean_body
from scripts.continuous_exam import assess
from tests.test_production_backend import Embed, Retriever, Model, service

NEWS = 'Petikan berita: Majlis itu berlangsung di Melaka pada hari Selasa. Seramai 40 orang guru menghadirinya. Berdasarkan petikan sahaja, di manakah majlis berlangsung dan berapakah jumlah guru yang hadir?'
CORRECTION = 'Betulkan semua kesalahan dalam ayat ini dan jelaskan pembetulannya: Borang itu di ambil oleh Ali lalu di hantar ke pada gurunya.'


def test_supplied_targets_precede_history_ambiguity():
    for query in (NEWS, CORRECTION, 'Semak ayat ini: "Surat itu di ambil oleh Ali."', 'Teks: Ali membawa kad. Soalan: Apakah yang dibawa oleh Ali?'):
        assert not requires_context(query)
    for query in ('Berikan dua contoh ayat yang betul untuk setiap satu daripada kata tersebut', 'Mengapa?', 'Yang tadi itu?'):
        assert requires_context(query)
    task = passage_task(NEWS)
    assert '40 orang' in task.passage and task.question.startswith('Berdasarkan petikan')
    assert passage_task('Berita terkini tentang bahasa Melayu?') is None


def test_news_reading_never_embeds_or_requests_history():
    model=Model([json.dumps({'answer':'Majlis itu berlangsung di Melaka dan dihadiri 40 orang guru.', 'quotes':['di Melaka', '40 orang guru']}), '{"supported":true}'])
    svc=service(model)
    class NoEmbedding:
        async def aencode(self,*args):raise AssertionError('Passage task must not embed')
    svc.embedder=NoEmbedding()
    result=asyncio.run(svc.chat(ChatRequest(question=NEWS)))
    assert result.retrieval_source=='user_passage' and not result.insufficient_context


def test_bibliography_backstop_preserves_ordinary_facts_and_supplied_titles():
    fake="Batik menggunakan lilin. Menurut Suryo Djojohadi (1996), buku 'Batik: Sejarah, Teknik, dan Kesenian' menerangkan teknik ini."
    assert has_unverified_references(fake)
    assert strip_unverified_references(fake)=='Batik menggunakan lilin.'
    assert strip_unverified_references('Acara Ali berlangsung pada 2026.')=='Acara Ali berlangsung pada 2026.'
    assert clean_body('Jawapan.\n\nRujukan:\nPengarang Palsu (2000). Buku Palsu.')=='Jawapan.'
    assert clean_body('Ali membaca buku "Warisan".', supplied_text=True)=='Ali membaca buku "Warisan".'
    assert 'https://' not in clean_body('Jawapan. Rujukan: https://example.com/test')


def test_phrase_analysis_uses_actual_article_not_generic_copula_examples():
    q="Berdasarkan artikel 'Perihal Kata Pemeri', mengapa warna putih boleh hadir selepas 'ialah' dalam frasa nama? Bezakan kepala frasa dengan penerang."
    rows=[{'id':f'reviewed-{i}', 'kind':'rule', 'title':title, 'snippet':text, 'url':url} for i,(title,text,url) in enumerate(reviewed_rules(q))]
    answer=reviewed_rule_answer(q,rows)
    assert answer and 'warna ialah inti' in answer and 'putih ialah penerang' in answer
    assert 'Ali ialah seorang guru' not in answer
    assert not source_matches_query(q, {'title':'Kata pemeri umum', 'snippet':'Ialah sebelum frasa nama.', 'url':'https://dbp.gov.my/x'})


def test_news_topic_publication_date_and_publisher_are_required():
    q='Berikan dua berita terkini tentang bahasa Melayu.'
    now=datetime.now(timezone.utc)
    good={'title':'Bahasa Melayu diperkasa', 'snippet':'Program bahasa Melayu.', 'url':'https://bernama.com/bm/am/news.php?id=1', 'published_at':now.isoformat()}
    assert source_matches_query(q,good)
    assert not source_matches_query(q,{**good,'title':'Pesta pelancongan', 'snippet':'Pelancongan di Pahang.'})
    assert not source_matches_query(q,{**good,'published_at':(now-timedelta(days=30)).isoformat()})
    assert not source_matches_query(q,{**good,'published_at':None})
    assert not source_matches_query('Berikan berita Bernama tentang bahasa Melayu.',{**good,'url':'https://fake-bernama.com/news'})


def test_unattested_word_is_qualified_not_claimed_absent_or_present():
    q="Adakah 'mentakafulkan' boleh menggantikan menginsuranskan?"
    text=lexical_attestation_note(q,'Takaful ialah insurans berdasarkan prinsip Islam. Bentuk mentakafulkan belum disahkan.')
    assert 'belum dapat disahkan' in text and 'tidak bermaksud' in text
    assert lexical_attestation_note(q,'mentakafulkan: definisi yang disahkan dalam rekod.') is None


def test_legacy_or_nonfinite_env_cannot_expand_deadlines():
    for value in (48,100,float('inf'),float('nan'),0,-1):
        settings=Settings(request_timeout_s=value,llm_timeout_s=value)
        assert 0 < settings.request_timeout_s <=15 and 0 < settings.llm_timeout_s <=10
    with patch.dict('os.environ',{'REQUEST_TIMEOUT_S':'48','LLM_TIMEOUT_S':'60'}):
        assert Settings.from_env().request_timeout_s==15


def test_api_timeout_and_model_failure_are_operational_not_missing_evidence(tmp_path):
    settings=Settings(gateway_token='test-only',rate_limit_per_min=0,request_timeout_s=.04,cache_path='',rules_path='',kg_path='',live_jsonl_path='',web_search_enabled=False,feedback_path=str(tmp_path/'feedback.db'))
    app=create_app(settings,embedder=Embed(),llm=Model(),dbp_dense=Retriever(),general=types.SimpleNamespace(ok=False))
    cancelled=[]
    async def slow(req):
        try:await asyncio.sleep(10)
        finally:cancelled.append(True)
    async def offline(req):raise LLMError('offline')
    with TestClient(app) as client:
        for impl in (slow,offline):
            app.state.svc.chat=impl
            start=time.monotonic()
            result=client.post('/api/chat',headers={'X-Gateway-Token':'test-only'},json={'question':'Apakah fungsi tanda soal?'} )
            assert time.monotonic()-start<2
            assert result.status_code==200
            data=result.json()
            assert data['service_status']=='temporary_unavailable' and data['retryable'] and not data['insufficient_context']
            assert data['model_used']=='none' and not data['sources']
            case={'expected_http':200,'expect':'answer','required':[],'forbidden':[]}
            assert assess(case,200,data,.04)['outcome']=='error'
    assert cancelled


def test_multi_error_target_can_include_explanation_in_the_instruction():
    from api.correction import correction_sentence, correct_sentence
    sentence=correction_sentence(CORRECTION)
    assert sentence=='Borang itu di ambil oleh Ali lalu di hantar ke pada gurunya.'
    model=Model([json.dumps({'corrected_sentence':'Borang itu diambil oleh Ali lalu dihantar kepada gurunya.','issues':[{'original':'di hantar ke pada','correction':'dihantar kepada','explanation':'Huruf s tidak diperlukan.'}]}),'{"correct":true}'])
    result=asyncio.run(correct_sentence(CORRECTION,sentence,'',model,'test'))[0]
    assert 'Huruf s' not in result and 'Awalan pasif di-' in result and 'Kata sendi kepada' in result
