import asyncio
import base64
import io
import json
import types
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from api.vision import normalize_image, VisionClient, VisionError, ImageInputError
from api.main import create_app, Settings
from tests.test_production_backend import Embed, Model, Retriever


def image_url(fmt='PNG', size=(320,320)):
    out=io.BytesIO();Image.new('RGB',size,'white').save(out,format=fmt)
    return 'data:image/'+{'PNG':'png','JPEG':'jpeg','WEBP':'webp'}[fmt]+';base64,'+base64.b64encode(out.getvalue()).decode()


@pytest.mark.parametrize('fmt',['PNG','JPEG','WEBP'])
def test_images_are_decoded_and_normalized_without_metadata(fmt):
    result=normalize_image(image_url(fmt))
    assert result.startswith('data:image/jpeg;base64,')
    with Image.open(io.BytesIO(base64.b64decode(result.split(',')[1]))) as image:
        assert image.size==(320,320) and not image.getexif()


@pytest.mark.parametrize('size',[(64,64),(223,448),(448,223),(224,4096)])
def test_small_or_too_narrow_images_rejected(size):
    with pytest.raises(ImageInputError):normalize_image(image_url(size=size))


def test_minimum_supported_size_accepted():
    normalize_image(image_url(size=(224,224)))


@pytest.mark.parametrize('value',[
    'https://127.0.0.1/private','data:image/svg+xml;base64,PHN2Zz4=',
    'data:image/png;base64,AAAA','data:image/jpeg;base64,@@@@',
    'data:image/png;base64,'+'A'*2_800_001,
])
def test_invalid_images_urls_svg_and_oversize_fail_closed(value):
    with pytest.raises(ImageInputError):normalize_image(value)


def test_mime_mismatch_and_oversize_dimensions_rejected():
    with pytest.raises(ImageInputError):normalize_image(image_url().replace('image/png','image/jpeg'))
    with pytest.raises(ImageInputError):normalize_image(image_url(size=(4097,10)))


def test_vision_sends_original_image_for_semantic_answer_and_verification():
    calls=[]
    def handler(request):
        if request.url.path.endswith('/models'):
            calls.append({});return httpx.Response(200,json={'data':[{'id':'vision'}]})
        data=json.loads(request.content);calls.append(data)
        text=json.dumps({'answer':'Papan tanda meminta pelawat berhenti.','insufficient_context':False}) if len(calls)==2 else '{"supported":true}'
        return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':text}}]})
    async def go():
        client=VisionClient('http://local/v1','vision',transport=httpx.MockTransport(handler))
        try:
            assert await client.ready()
            answer,insufficient=await client.analyze('Apakah maksud tanda ini?',image_url())
            assert answer=='Papan tanda meminta pelawat berhenti.' and not insufficient
        finally:await client.aclose()
    asyncio.run(go())
    assert len(calls)==3
    assert all(c['messages'][1]['content'][1]['type']=='image_url' for c in calls[1:])
    assert 'OCR' not in calls[-1]['messages'][1]['content'][0]['text']


@pytest.mark.parametrize('raw,finish',[
    ('<think>private</think>{"answer":"x","insufficient_context":false}','stop'),
    ('not json','stop'),('{"answer":"unfinished","insufficient_context":false}','length'),
])
def test_vision_never_serves_reasoning_malformed_or_truncated_output(raw,finish):
    def handler(_):return httpx.Response(200,json={'choices':[{'finish_reason':finish,'message':{'content':raw}}]})
    async def go():
        c=VisionClient('http://local/v1','vision',transport=httpx.MockTransport(handler))
        try:
            with pytest.raises(VisionError):await c.analyze('Ringkaskan',image_url())
        finally:await c.aclose()
    asyncio.run(go())


def test_vision_checker_rejects_unsupported_answer():
    replies=iter(['{"answer":"Bayaran RM999.","insufficient_context":false}','{"supported":false}'])
    def handler(_):return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':next(replies)}}]})
    async def go():
        c=VisionClient('http://local/v1','vision',transport=httpx.MockTransport(handler))
        try:
            answer,insufficient=await c.analyze('Bayaran?',image_url())
            assert insufficient and 'RM999' not in answer
        finally:await c.aclose()
    asyncio.run(go())


@pytest.mark.parametrize('answer',['Tidak ada yuran keahlian yang disebutkan.',
                                  'The fee is not specified in the notice.',
                                  'الرسوم غير مذكورة في الإعلان.'])
def test_verified_absence_is_marked_insufficient_even_if_model_flag_is_false(answer):
    replies=iter([json.dumps({'answer':answer,'insufficient_context':False}),'{"supported":true}'])
    def handler(_):return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':next(replies)}}]})
    async def go():
        c=VisionClient('http://local/v1','vision',transport=httpx.MockTransport(handler))
        try:
            output,insufficient=await c.analyze('What fee is stated?',image_url())
            assert output==answer and insufficient
        finally:await c.aclose()
    asyncio.run(go())


def test_image_handler_authenticated_isolated_from_rag_and_not_stored(tmp_path):
    s=Settings(gateway_token='test',web_search_enabled=False,cache_path='',rules_path='',kg_path='',live_jsonl_path='',feedback_path=str(tmp_path/'f.db'))
    app=create_app(s,embedder=Embed(),llm=Model(),dbp_dense=Retriever(),general=types.SimpleNamespace(ok=False))
    with TestClient(app) as client:
        assert client.get('/api/health').json()['capabilities']['vision'] is False
        app.state.svc.chat=AsyncMock(side_effect=AssertionError('image must bypass RAG/cache/index'))
        app.state.vision.analyze=AsyncMock(return_value=('Maksud imej ini ialah berhenti.',False))
        body={'question':'Maksud imej?','image':image_url()}
        assert client.post('/api/chat',json=body).status_code==401
        reply=client.post('/api/chat',headers={'X-Gateway-Token':'test','X-Image-Upload':'1'},json=body)
        assert reply.status_code==200 and reply.json()['intent']=='IMAGE_UNDERSTANDING'
        assert not reply.json()['contexts']
        assert not (tmp_path/'f.db').exists()


def test_body_size_limit_counts_actual_stream_not_only_header():
    s=Settings(gateway_token='test',web_search_enabled=False,cache_path='',rules_path='',kg_path='',live_jsonl_path='')
    app=create_app(s,embedder=Embed(),llm=Model(),dbp_dense=Retriever(),general=types.SimpleNamespace(ok=False))
    with TestClient(app) as client:
        response=client.post('/api/chat',headers={'X-Gateway-Token':'test'},content=iter([b'x'*20000,b'x'*20000]))
        assert response.status_code==413


def test_tiny_image_returns_422_without_calling_the_vision_provider():
    s=Settings(gateway_token='test',vision_model='vision',web_search_enabled=False,
               cache_path='',rules_path='',kg_path='',live_jsonl_path='')
    app=create_app(s,embedder=Embed(),llm=Model(),dbp_dense=Retriever(),general=types.SimpleNamespace(ok=False))
    with TestClient(app) as client:
        app.state.vision.http.post=AsyncMock(side_effect=AssertionError('Tiny image must never reach inference'))
        response=client.post('/api/chat',headers={'X-Gateway-Token':'test','X-Image-Upload':'1'},
                             json={'question':'Apakah warna imej?','image':image_url(size=(64,64))})
        assert response.status_code==422 and '224' in response.json()['detail']
        app.state.vision.http.post.assert_not_called()


def test_normalized_visual_tokens_are_bounded_even_for_compressible_images():
    result=normalize_image(image_url(size=(3500,3000)))
    with Image.open(io.BytesIO(base64.b64decode(result.split(',')[1]))) as image:
        assert image.width*image.height<=1_000_000 and max(image.size)<=2048
