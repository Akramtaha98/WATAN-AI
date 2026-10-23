"""Source-only operations and screenshot regressions; no external services."""
import asyncio,json
from unittest.mock import AsyncMock
import pytest
from fastapi.testclient import TestClient
from api.text_processing import TextTask,TextProcessingError,text_task,transform_text,source_values
from api.language_assistance import reviewed_surface_choices
from api.main import create_app,Settings
from tests.test_production_backend import Model,Embed,Retriever,service


def response(text,fragments=None):return json.dumps({'result':text,'ambiguous_fragments':fragments or []},ensure_ascii=False)
def model_for(text,fragments=None,review=True):return Model([response(text,fragments),json.dumps({'supported':review})])
def run(task,model):return asyncio.run(transform_text(task,model,'model'))

@pytest.mark.parametrize('question',[
 'betulkan ayat berikut: 1. Menulis pada papan putih atau di papan putih.',
 'Pilih ayat yang betul: Menulis di papan putih atau pada papan putih.',
 'Menulis pada papan putih atau di papan putih. mana yang betul?',
])
def test_single_choice_is_not_treated_as_a_composed_sentence(question):
    assert text_task(question) is None
    result=reviewed_surface_choices(question,'Ayat yang gramatis ialah menulis pada papan putih.')
    assert result and 'pada papan putih' in result and 'Kata sendi' in result


def test_choice_request_routes_before_the_sentence_corrector():
    svc=service();svc.s=Settings(language_assistance_enabled=True)
    result=asyncio.run(svc._language_assistance('betulkan ayat berikut: 1. Menulis pada papan putih atau di papan putih.','menulis pada papan putih'))
    assert result and result.model_used=='reviewed-language-choice-v2' and not svc.llm.calls
    assert 'pecahkan' not in result.answer


def test_unknown_choice_is_not_authorized_by_an_unrelated_reference():
    assert reviewed_surface_choices('Pilih: Menampal gambar pada dinding atau di dinding.','menulis pada papan putih') is None
    answer=reviewed_surface_choices('Menampal gambar pada dinding atau di dinding. mana yang betul?','Menampal ialah merekatkan sesuatu pada sesuatu.')
    assert answer and 'bukan semua' in answer and 'pada dinding' in answer


def test_only_explicit_operations_extract_their_supplied_source():
    t=text_task('Terjemahkan ke bahasa Inggeris: Saya tidak hadir pada hari Isnin.')
    assert t==TextTask('Saya tidak hadir pada hari Isnin.','translate','en')
    assert text_task('Tulis semula: Ali di rumah.')==TextTask('Ali di rumah.','rephrase')
    assert text_task('Terjemahkan: Ali di rumah.').target_language==''
    assert text_task('Translate to English', 'أنا في المنزل.').text=='أنا في المنزل.'
    assert text_task('Apakah maksud perkataan terjemahan?') is None
    assert text_task('Betulkan dan jelaskan ayat: Ali makan.') is None


def test_broken_input_is_transformed_without_retrieval_or_inventing_a_subject():
    model=model_for('Ali diminta membawa buku kepada guru.')
    result,_,_=run(TextTask('Ali di minta membawa buku ke pada guru.','correct'),model)
    assert result=='Ali diminta membawa buku kepada guru.'
    payload=json.loads(model.calls[0][1]['content'])
    assert set(payload)=={'source','operation','target_language'}
    assert not any(w in payload for w in ('history','reference','context','sources'))


def test_ambiguity_reports_exact_fragments_and_keeps_the_clear_portion():
    model=model_for('Ali tiba pada hari Isnin.',['xqz ... ??'])
    result,_,fragments=run(TextTask('Ali tiba hari Isnin. xqz ... ??','rephrase'),model)
    assert result.startswith('Ali tiba pada hari Isnin.') and 'kabur' in result and 'tidak diteka' in result
    assert fragments==['xqz ... ??']
    assert 'Selasa' not in result

@pytest.mark.parametrize('source,result',[
 ('Ali membayar RM50.','Ali paid RM500.'),
 ('There are two books.','Terdapat tiga buah buku.'),
 ('Buku diterbitkan pada 2024.','The book was published in 2026.'),
])
def test_added_or_changed_numbers_never_reach_a_review_or_response(source,result):
    model=Model([response(result)])
    with pytest.raises(TextProcessingError):run(TextTask(source,'translate','en'),model)
    assert len(model.calls)==1


def test_equivalent_digit_forms_and_word_to_digit_translation_are_supported():
    assert source_values('Terdapat dua buku.')=={'2'}
    assert source_values('dua belas')=={'12'}
    assert source_values('٢٠٢٤')=={'2024'}
    assert run(TextTask('Terdapat dua buku.','translate','en'),model_for('There are 2 books.'))[0]=='There are 2 books.'

@pytest.mark.parametrize('payload',[
 '{not json}',response('Ali went to Kuala Lumpur.'),response('Valid.',['not in the source']),response('<think>private</think>Valid.')
])
def test_unverified_facts_malformed_json_and_guessed_fragments_are_rejected(payload):
    model=Model([payload,'{"supported":false}'])
    with pytest.raises(TextProcessingError):run(TextTask('Ali pergi.','translate','en'),model)


def test_complete_ambiguity_is_explicit_instead_of_guessing():
    result,_,_=run(TextTask('xqz ??','rephrase'),model_for('',['xqz ??']))
    assert 'kabur' in result and 'tidak diteka' in result


def client(model):
    return TestClient(create_app(Settings(gateway_token='test-only',rate_limit_per_min=0,cache_path='',rules_path='',kg_path='',live_jsonl_path=''),embedder=Embed(),llm=model,dbp_dense=Retriever()))


def test_api_translation_ignores_history_and_does_not_retrieve():
    model=model_for('Ali did not attend on Monday.')
    with client(model) as c:
        svc=c.app.state.svc;svc.chat=AsyncMock(side_effect=AssertionError('RAG must not run'))
        d=c.post('/api/chat',headers={'X-Gateway-Token':'test-only'},json={'question':'Terjemahkan ke bahasa Inggeris: Ali tidak hadir pada hari Isnin.','history':[{'role':'user','content':'Yuran baharu ialah RM999.'}]}).json()
        assert d['answer']=='Ali did not attend on Monday.' and d['retrieval_source']=='user_text'
        assert not d['sources'] and not d['cached'] and len(model.calls)==2
        assert '999' not in str(model.calls)


def test_missing_translation_target_clarifies_before_generation():
    model=Model()
    with client(model) as c:
        d=c.post('/api/chat',headers={'X-Gateway-Token':'test-only'},json={'question':'Terjemahkan: Ali di rumah.'}).json()
        assert d['intent']=='clarify' and 'bahasa sasaran' in d['answer'] and not model.calls


def test_translation_endpoint_returns_only_reviewed_supplied_text():
    with client(model_for('Ali is at home.')) as c:
        r=c.post('/api/translate',headers={'X-Gateway-Token':'test-only'},json={'text':'Ali di rumah.'})
        assert r.status_code==200 and r.json()['translation']=='Ali is at home.'
        assert r.json()['fallback_used'] is False
    with client(model_for('An invented event.',review=False)) as c:
        assert c.post('/api/translate',headers={'X-Gateway-Token':'test-only'},json={'text':'Ali di rumah.'}).status_code==503


def test_text_completion_budget_stays_within_the_running_model_window():
    from api.main import VLLMClient,LLMError
    from unittest.mock import AsyncMock
    llm=VLLMClient(Settings())
    llm.prompt_budget=AsyncMock(return_value=(4000,8192,768))
    llm._chat_once=AsyncMock(return_value=response('A complete translation.'))
    asyncio.run(llm.transform_json('m',[],schema={'type':'object'}))
    assert llm._chat_once.call_args.kwargs['max_tokens']==2048
    llm.prompt_budget=AsyncMock(return_value=(7000,8192,768))
    with pytest.raises(LLMError):asyncio.run(llm.transform_json('m',[],schema={'type':'object'}))
    assert llm._chat_once.await_count==1
    asyncio.run(llm.aclose())


def test_unintelligible_fragment_is_only_reported_in_the_ambiguity_note():
    result,_,_=run(TextTask('Ali tiba. xqz ??','rephrase'),model_for('Ali tiba. xqz ??',['xqz ??']))
    body=result.split('\n\nBahagian',1)[0]
    assert body=='Ali tiba.' and result.count('xqz ??')==1


def test_clear_source_question_is_translated_rather_than_answered():
    model=model_for('Who owns this house?')
    result,_,ambiguous=run(TextTask('Siapakah pemilik rumah ini?','translate','en'),model)
    assert result=='Who owns this house?' and not ambiguous
    assert 'house' in result and 'Ali' not in result


def test_colon_inside_a_quoted_source_does_not_drop_its_factual_prefix():
    q="Tulis semula 'Ali berkata: buku itu milik Siti.'"
    assert text_task(q).text=='Ali berkata: buku itu milik Siti.'
    assert text_task('Translate to English: "Ali berkata: buku itu milik Siti."').text=='Ali berkata: buku itu milik Siti.'


def test_blank_source_clarifies_without_generation_and_oversize_is_validation_error():
    model=Model()
    with client(model) as c:
        h={'X-Gateway-Token':'test-only'}
        d=c.post('/api/chat',headers=h,json={'question':'Terjemahkan ke bahasa Inggeris: '}).json()
        assert d['intent']=='clarify' and not model.calls
        r=c.post('/api/chat',headers=h,json={'question':'Translate to English','context':'a'*4001})
        assert r.status_code==422 and not model.calls


@pytest.mark.parametrize('header,expected',[
 ('Translate from English to Malay','ms'),
 ('Translate from Malay to English','en'),
 ('Terjemahkan daripada bahasa Arab ke bahasa Melayu','ms'),
 ('Terjemahkan dalam bahasa Inggeris','en'),
 ('Translate English or Arabic',''),
])
def test_translation_direction_never_uses_the_source_language_as_the_target(header,expected):
    assert text_task(header+': A supplied sentence.').target_language==expected


def test_quoted_language_examples_are_server_restored_and_cannot_be_mistranslated():
    class LiteralModel(Model):
        async def chat(self,models,messages,thinking):
            self.calls.append(messages)
            if len(self.calls)==1:
                payload=json.loads(messages[1]['content'])
                keys=__import__('re').findall(r'SOURCE_FORM_[a-f0-9]+_\d+',payload['source'])
                assert len(keys)==2 and 'papan putih' not in payload['source']
                return response(f"The appropriate expression is {keys[0]}. The preposition {keys[1]} marks the place of writing."),'m'
            review=json.loads(messages[1]['content'])
            assert 'papan putih' not in review['source'] and 'papan putih' not in review['result']
            assert set(__import__('re').findall(r'SOURCE_FORM_[a-f0-9]+_\d+',review['source']))==set(__import__('re').findall(r'SOURCE_FORM_[a-f0-9]+_\d+',review['result']))
            return '{"supported":true}','m'
    source="Bentuk yang sesuai ialah 'Menulis pada papan putih'. Kata sendi 'pada' menunjukkan tempat menulis."
    result,_,_=run(TextTask(source,'translate','en'),LiteralModel())
    assert "'Menulis pada papan putih'" in result and "'pada'" in result
    assert 'SOURCE_FORM_' not in result and 'blackboard' not in result
    bad=Model([response("The expression is 'Writing on the blackboard'.")])
    with pytest.raises(TextProcessingError):run(TextTask(source,'translate','en'),bad)


def test_non_linguistic_reported_speech_is_translated_normally():
    source="Ali berkata, 'Saya tidak hadir pada hari Isnin.'"
    result,_,_=run(TextTask(source,'translate','en'),model_for("Ali said, 'I was not present on Monday.'"))
    assert result=="Ali said, 'I was not present on Monday.'"


def test_whole_readable_sentence_ambiguity_gets_one_narrow_retry_not_false_refusal():
    source='Siti di minta menulis di papan qxz.'
    model=Model([response(source,[source]),response('Siti diminta menulis.',['di papan qxz.']),'{"supported":true}'])
    result,_,fragments=run(TextTask(source,'correct'),model)
    assert 'Siti diminta menulis.' in result and fragments==['di papan qxz.']
    assert 'whole readable source' in model.calls[1][0]['content']


def test_editing_specialist_is_source_only_fallback_after_false_whole_sentence_ambiguity():
    source='Siti di minta menulis di papan putin.'
    model=Model([response(source,[source]),response(source,[source]),'{"supported":false}',json.dumps({'corrected_sentence':'Siti diminta menulis di papan putih.','issues':[{'original':'papan putin','correction':'papan putih','explanation':'Pembetulan ejaan.'}]}),'{"correct":true}'])
    result,_,fragments=run(TextTask(source,'correct'),model)
    assert result=='Siti diminta menulis di papan putih.' and fragments==[]
    specialist=json.loads(model.calls[3][1]['content'])
    assert specialist['sentence']==source and specialist['reference']==''
