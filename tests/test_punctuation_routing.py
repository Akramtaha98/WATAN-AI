"""Punctuation questions must work beyond the gateway's fresh-chat shortcut."""
import asyncio
import pytest
from api.main import ChatRequest, Intent, route_intent
from tests.test_production_backend import service, Model

@pytest.mark.parametrize('query', ['Apakah fungsi tanda soal?', 'Terangkan kegunaan tanda soal.', 'Apakah fungsi tanda koma?'])
def test_punctuation_is_language(query):
    assert route_intent(query) is Intent.DBP_GRAMMAR_FLOW

@pytest.mark.parametrize('mode', ['auto', 'deep'])
@pytest.mark.parametrize('history', [[], [{'role':'user','content':'Hai'}, {'role':'assistant','content':'Salam!'}]])
def test_reviewed_question_with_history_or_deep(mode, history):
    svc = service(Model())
    result = asyncio.run(svc.chat(ChatRequest(question='Apakah fungsi tanda soal?', reasoning_mode=mode, history=history, use_cache=False)))
    assert not result.insufficient_context
    assert 'akhir ayat tanya' in result.answer
    assert result.sources

@pytest.mark.parametrize('query', ['Berapakah harga pasport?', 'Apakah syarat perkhidmatan ini?'])
def test_unrelated_queries_stay_general(query):
    assert route_intent(query) is Intent.GENERAL_KNOW_FLOW

@pytest.mark.parametrize('mode', ['auto', 'deep'])
def test_starter_spelling_has_reviewed_evidence(mode):
    svc = service(Model())
    result = asyncio.run(svc.chat(ChatRequest(question='Apakah ejaan yang betul bagi kerjasama?', reasoning_mode=mode, use_cache=False)))
    assert not result.insufficient_context and result.sources
    assert 'satu perkataan' in result.answer
