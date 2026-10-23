import asyncio,json
import pytest
from fastapi.testclient import TestClient
from api.main import create_app,Settings
from api.output_policy import is_malay,request_rejection,present_answer,clean_body
from api.correction import known_edits,correct_sentence
from tests.test_production_backend import Embed,Model,Retriever

@pytest.mark.parametrize('text',['كيف أقدم الطلب؟','What documents are required?','Bonjour, pouvez-vous expliquer?','请解释这个规则','Please explain kata pemeri.'])
def test_foreign_queries_are_blocked_without_generation(text):
    model=Model()
    app=create_app(Settings(gateway_token='test-only',rate_limit_per_min=0,cache_path='',rules_path='',kg_path='',live_jsonl_path=''),embedder=Embed(),llm=model,dbp_dense=Retriever())
    with TestClient(app) as c:
        d=c.post('/api/chat',headers={'X-Gateway-Token':'test-only'},json={'question':text}).json()
        assert d['intent']=='LANGUAGE_RESTRICTION' and 'Bahasa Melayu' in d['answer']
        assert not model.calls


def test_malay_passages_and_complete_fixes_are_accepted():
    for q in ['Betulkan ayat ini.','Berikan dua contoh untuk setiap satu.','Perkhidmatan ini?','Ali makan.','Ayat tersebut bukan ayat perintah.']:
        assert is_malay(q),q
    assert request_rejection('Apakah maksud perkataan ini?','هذه فقرة عربية.')
    assert 'terjemahan' in request_rejection('Sila terjemahkan ayat ini kepada bahasa Inggeris.')
    assert present_answer('This is an English answer.') != 'This is an English answer.'
    assert clean_body('Jawapan.\n\nRujukan: https://prpm.dbp.gov.my/a')=='Jawapan.'
    assert clean_body('Menurut [DBP](https://dbp.gov.my/a), ejaan ini betul.')=='Menurut DBP, ejaan ini betul.'


def test_every_known_error_is_fixed_in_the_final_sentence_not_just_the_explanation():
    sentence='Para pelajar-pelajar di minta untuk mengulangkaji nota supaya agar lulus dan buku di ambil ke pada guru.'
    raw=json.dumps({'corrected_sentence':sentence,'issues':[]})
    model=Model([raw,'{"correct":true}'])
    answer,_=asyncio.run(correct_sentence('Betulkan ayat ini.',sentence,'Awalan pasif di- dirangkaikan.',model,'m'))
    final=answer.split('Pembetulan:')[0]
    for original,replacement,_ in known_edits(sentence):
        assert original.casefold() not in final.casefold()
        assert replacement.casefold() in final.casefold()
    assert 'di minta → diminta' in answer and 'di ambil → diambil' in answer and 'ke pada → kepada' in answer


def test_locative_preposition_is_not_joined_and_partial_correction_cannot_escape():
    assert known_edits('Ali berada di rumah dan di sekolah.')==[]
    model=Model([json.dumps({'corrected_sentence':'Ali di rumah.','issues':[]}),'{"correct":false}']*2)
    assert asyncio.run(correct_sentence('Betulkan ayat ini.','Ali di rumah.','',model,'m')) is None


def test_book_inside_sentence_does_not_turn_editing_into_book_metadata_lookup():
    from api.language_assistance import eligible_language_assistance
    assert eligible_language_assistance("Betulkan ayat 'Buku itu di ambil oleh Ali dan diserahkan ke pada guru.'")
    assert not eligible_language_assistance("Betulkan ayat 'Ali membaca.' dan nyatakan edisi buku itu.")

def test_valid_sentence_is_not_reported_as_an_error():
    original='Ali tinggal di rumah.'
    model=Model([json.dumps({'corrected_sentence':original,'issues':[{'original':'di rumah','correction':'di rumah','explanation':'Tiada kesalahan.'}]}),'{"correct":true}'])
    answer,_=asyncio.run(correct_sentence('Semak ayat ini.',original,'',model,'m'))
    assert 'Tiada pembetulan diperlukan.' in answer and '→' not in answer

def test_correction_never_reuses_a_pre_policy_cached_answer():
    from tests.test_production_backend import service
    from api.main import ChatRequest,Generated
    svc=service()
    def forbidden_cache(*args):raise AssertionError('Ayat suntingan mesti disemak semula')
    svc.cache.get_exact=forbidden_cache
    async def checked(*args):return Generated('Ali diminta datang.','m','language_assistance',[],cacheable=False)
    svc._language_assistance=checked
    result=asyncio.run(svc.chat(ChatRequest(question="Betulkan ayat 'Ali di minta datang.'",use_cache=True)))
    assert result.answer=='Ali diminta datang.' and not result.cached

def test_valid_alternative_conjunction_is_not_rejected():
    sentence='Ali di minta datang supaya agar belajar.'
    model=Model([json.dumps({'corrected_sentence':'Ali diminta datang agar belajar.','issues':[]}),'{"correct":true}'])
    answer,_=asyncio.run(correct_sentence('Betulkan ayat ini.',sentence,'',model,'m'))
    assert 'agar belajar' in answer and 'supaya agar → agar' in answer


def test_retry_receives_specific_final_sentence_review_errors():
    raw=json.dumps({'corrected_sentence':'Ali makan nasi.','issues':[]})
    model=Model([raw,'{"correct":false,"errors":["Semak maksud ayat akhir."]}',raw,'{"correct":true}'])
    result=asyncio.run(correct_sentence('Semak ayat ini.','Ali makan nasi.','',model,'m'))
    assert result and json.loads(model.calls[2][1]['content'])['previous_errors']==['Semak maksud ayat akhir.']
