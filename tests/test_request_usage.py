"""Token accounting for the platform adapter, including retries and cancellations."""
import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest

from api.main import LLMError, Settings, VLLMClient
from api.request_usage import capture_usage, mark_unmeasured, record_usage


def test_exact_totals_nested_context_and_missing_usage():
    with capture_usage() as outer:
        record_usage({'prompt_tokens': 20, 'completion_tokens': 5})
        with capture_usage() as inner:
            record_usage({'prompt_tokens': 9, 'completion_tokens': 2})
        record_usage({'prompt_tokens': 3, 'completion_tokens': 1})
    assert outer.public() == dict(prompt_tokens=23, completion_tokens=6, total_tokens=29, generations=2, measured=True)
    assert inner.public()['total_tokens'] == 11
    # No request meter must be changed after context cleanup.
    record_usage({'prompt_tokens': 999, 'completion_tokens': 999})
    assert outer.public()['total_tokens'] == 29
    with capture_usage() as meter:
        record_usage(None)
        record_usage({'prompt_tokens': True, 'completion_tokens': 2})
        record_usage({'prompt_tokens': 3, 'completion_tokens': -1})
    assert meter.measured is False and meter.public()['total_tokens'] == 0


def test_concurrent_requests_do_not_bill_each_other():
    async def request(n):
        with capture_usage() as meter:
            await asyncio.sleep(0)
            record_usage({'prompt_tokens': n, 'completion_tokens': 1})
            await asyncio.sleep(0)
            return meter.public()
    async def run():
        return await asyncio.gather(request(4), request(8))
    assert [item['total_tokens'] for item in asyncio.run(run())] == [5, 9]


def response(finish='stop', usage=True):
    return httpx.Response(200, json={
        'usage': {'prompt_tokens': 10, 'completion_tokens': 2} if usage else None,
        'choices': [{'finish_reason': finish, 'message': {'content': 'Jawapan.'}}],
    })


def test_validation_retry_is_billed_and_missing_usage_never_estimated():
    async def run():
        llm = VLLMClient(Settings())
        try:
            llm.http.post = AsyncMock(side_effect=[response('length'), response()])
            with capture_usage() as meter:
                assert await llm._chat_once('m', [], False) == 'Jawapan.'
            assert meter.public()['total_tokens'] == 24 and meter.generations == 2
            llm.http.post = AsyncMock(return_value=response(usage=False))
            with capture_usage() as unknown:
                await llm._chat_once('m', [], False)
            assert unknown.measured is False
        finally:
            await llm.aclose()
    asyncio.run(run())


def test_cancelled_or_lost_generation_marks_usage_unknown():
    async def run():
        llm = VLLMClient(Settings())
        try:
            llm.http.post = AsyncMock(side_effect=asyncio.CancelledError())
            with capture_usage() as cancelled:
                with pytest.raises(asyncio.CancelledError):
                    await llm._chat_once('m', [], False)
            assert cancelled.measured is False
            llm.http.post = AsyncMock(side_effect=[httpx.ReadTimeout('lost'), response()])
            with capture_usage() as lost:
                await llm._chat_once('m', [], False)
            assert lost.measured is False and lost.public()['total_tokens'] == 12
            llm.http.post = AsyncMock(return_value=httpx.Response(200, json={'bad': 'response'}))
            with capture_usage() as malformed:
                with pytest.raises(LLMError):
                    await llm._chat_once('m', [], False)
            assert malformed.measured is False
        finally:
            await llm.aclose()
    asyncio.run(run())


def test_explicit_unknown_state_and_zero_generation_are_distinct():
    with capture_usage() as meter:
        assert meter.public()['measured'] and meter.generations == 0
        mark_unmeasured()
        assert meter.measured is False


def test_api_exposes_request_usage_and_capability_without_cross_request_carryover():
    from fastapi.testclient import TestClient
    from api.main import ChatResponse, create_app
    from tests.test_production_backend import Embed, Model, Retriever

    app = create_app(Settings(gateway_token='test-only', rate_limit_per_min=0,
        cache_path='', rules_path='', kg_path='', live_jsonl_path=''),
        embedder=Embed(), llm=Model(), dbp_dense=Retriever())
    async def generated(*args, **kwargs):
        record_usage({'prompt_tokens': 15, 'completion_tokens': 3})
        record_usage({'prompt_tokens': 4, 'completion_tokens': 1})
        return ChatResponse(answer='Jawapan disemak.', model_used='warisan3',
            retrieval_source='reviewed_dbp_rules', intent='dbp_grammar_flow', response_time_ms=1)
    with TestClient(app) as client:
        assert client.get('/api/health').json()['capabilities']['token_usage'] is True
        app.state.svc.chat = generated
        for _ in range(2):
            reply = client.post('/api/chat', headers={'X-Gateway-Token': 'test-only'},
                json={'question': 'Apakah kata pemeri?', 'use_cache': False})
            assert reply.status_code == 200
            assert reply.json()['usage'] == dict(prompt_tokens=19, completion_tokens=4,
                total_tokens=23, generations=2, measured=True)
