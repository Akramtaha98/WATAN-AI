import asyncio
import httpx
import pytest
from unittest.mock import AsyncMock, patch
from api.main import ChatRequest, Generated, Intent, Hit, LLMError, VLLMClient, Settings, NOT_FOUND
from api.response_guards import (InvalidResponse, clean_and_validate_response,
                                 resolve_service_reference, SERVICE_CLARIFICATION)
from tests.test_production_backend import service, Model

@pytest.mark.parametrize('question', [
    'Apakah syarat-syarat utama untuk memohon perkhidmatan ini dan apakah dokumen yang diperlukan?',
    'What documents do I need for this service?',
    'ما شروط هذه الخدمة والوثائق المطلوبة؟',
])
def test_ambiguous_request_makes_no_external_calls(question):
    svc = service()
    svc.embedder.aencode = AsyncMock(side_effect=AssertionError('must not embed'))
    svc._resolve_followup = AsyncMock(side_effect=AssertionError('must not rewrite'))
    svc._generate = AsyncMock(side_effect=AssertionError('must not retrieve'))
    svc.cache.get_exact = lambda *_: (_ for _ in ()).throw(AssertionError('must not read cache'))
    result = asyncio.run(svc.chat(ChatRequest(question=question, history=[{'role':'assistant','content':'service "KUSKOP"'}])))
    assert result.intent == 'clarify' and result.insufficient_context
    assert result.model_used == result.retrieval_source == 'none'
    assert not result.sources and not svc.llm.calls


def test_only_explicit_single_latest_user_entity_resolves_reference():
    q='Apakah dokumen perkhidmatan ini?'
    assert resolve_service_reference(q,[{'role':'user','content':'Saya bertanya tentang perkhidmatan "Pasport Malaysia".'}]) == 'Apakah dokumen Pasport Malaysia?'
    for history in [
        [{'role':'assistant','content':'perkhidmatan "KUSKOP"'}],
        [{'role':'user','content':'perkhidmatan "AA" atau perkhidmatan "BB"'}],
        [{'role':'user','content':'perkhidmatan "Pasport Malaysia"'},{'role':'user','content':'Sekarang soalan lain'}],
    ]: assert resolve_service_reference(q,history) is None
    named='Apakah syarat permohonan pasport Malaysia?'
    assert resolve_service_reference(named) == named

@pytest.mark.parametrize('text,expected', [
    ('1. Jawapan lengkap.\n2.','1. Jawapan lengkap.'),
    ('Jawapan.\n- \n*\n3)\n##','Jawapan.'),
    ('- Satu\n- [ ]\n- Dua','- Satu\n- Dua'),
    ('```text\n2.\n-\n```','```text\n2.\n-\n```'),
    ('# Tajuk\nJawapan؟','# Tajuk\nJawapan؟'),
])
def test_cleaner_preserves_content_and_code(text,expected):
    assert clean_and_validate_response(text) == expected

@pytest.mark.parametrize('text',['','2.\n-','```python\nprint(1)','Dokumen diperlukan:','Jawapan,'])
def test_cleaner_rejects_detectable_incomplete_output(text):
    with pytest.raises(InvalidResponse): clean_and_validate_response(text)


def test_verified_web_evidence_clears_final_insufficiency_and_cleans_markers():
    svc=service(Model(['{"supported":true,"source_ids":["r"]}']))
    hit=Hit('r','Tanda soal pada akhir ayat tanya.','web',1,'DBP','https://prpm.dbp.gov.my/')
    g=asyncio.run(svc._validate_generated('Apakah tanda soal?',Generated('Tanda soal pada akhir ayat tanya.\n2.','m','live_web_search',[hit.public()],insufficient=True),Intent.DBP_GRAMMAR_FLOW))
    assert not g.insufficient and g.contexts
    assert '\n2.' not in g.answer


def test_final_insufficient_result_is_never_served_as_detailed_requirements():
    svc=service()
    svc._generate=AsyncMock(return_value=Generated('Unverified requirement','m','live_web_search',[]))
    svc._validate_generated=AsyncMock(return_value=Generated('Unverified requirement','m','live_web_search',[],insufficient=True))
    result=asyncio.run(svc.chat(ChatRequest(question='Apakah syarat permohonan pasport Malaysia?')))
    assert result.answer == NOT_FOUND and result.insufficient_context and not result.sources
    assert len(svc.cache) == 0


def test_provider_length_termination_is_rejected():
    async def run():
        client=VLLMClient(Settings())
        await client.http.aclose()
        client.http=httpx.AsyncClient(base_url='http://test/v1',transport=httpx.MockTransport(
            lambda _:httpx.Response(200,json={'choices':[{'finish_reason':'length','message':{'content':'Ayat tidak lengkap'}}]})))
        try:
            with patch('api.main.asyncio.sleep',new=AsyncMock()):
                with pytest.raises(LLMError): await client._chat_once('m',[],False)
        finally: await client.aclose()
    asyncio.run(run())
