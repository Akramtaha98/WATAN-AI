import asyncio, dataclasses, json
import pytest
from api.language_assistance import eligible_language_assistance
from tests.test_production_backend import service, Model

@pytest.mark.parametrize('query', ['Adakah ayat ini ayat perintah? Mereka perlu didedahkan sejak kecil.', 'Adakah perkataan mentakafulkan betul bagi menggantikan menginsuranskan?', 'Lembing itu tidak ... ke tanah. A. tercacak B. tercucuk C. terpacak D. tertusuk', 'Pilih ayat yang betul: pada dinding atau di dinding.'])
def test_language_exercises_allowed(query):
    assert eligible_language_assistance(query)

@pytest.mark.parametrize('query', ['Apakah syarat perkhidmatan ini?', 'Apakah dokumen permohonan pasport?', 'Nyatakan edisi buku tatabahasa.', 'Apakah dos ubat yang betul?', 'Apakah maksud pelaburan saham terkini?', 'Berikan rujukan bagi ayat ini.'])
def test_external_claims_not_rescued(query):
    assert not eligible_language_assistance(query)

@pytest.mark.parametrize('review', ['{"correct":false}', 'invalid', '{"correct":"true"}'])
def test_rejected_review_never_served(review):
    svc=service(Model([json.dumps({'answer':'Ayat itu ialah ayat penyata.','confident':True}),review]))
    svc.s=dataclasses.replace(svc.s,language_assistance_enabled=True)
    assert asyncio.run(svc._language_assistance('Adakah ayat ini ayat perintah?')) is None

def test_model_knowledge_is_uncited_and_not_cached():
    svc=service(Model([json.dumps({'answer':'Ayat itu ialah ayat penyata.','confident':True}),'{"correct":true}']))
    svc.s=dataclasses.replace(svc.s,language_assistance_enabled=True)
    result=asyncio.run(svc._language_assistance('Adakah ayat ini ayat perintah?'))
    assert result and result.retrieval_source=='language_assistance' and not result.contexts and not result.cacheable


def test_full_multiple_choice_is_not_a_followup():
    from api.query_contextualizer import requires_context
    assert not requires_context("Lembing peserta itu tidak ... ke tanah. A. tercacak B. tercucuk C. terpacak D. tertusuk")
    assert requires_context("Berikan contoh untuk setiap satu daripada kata tersebut")


def test_exam_synonyms_do_not_invent_exclusive_key():
    from api.language_assistance import reviewed_language_note
    text=reviewed_language_note('Lembing itu ke tanah. A. tercacak B. tercucuk C. terpacak D. tertusuk','penggunaan kedua-duanya dinyatakan sama')
    assert text and text.startswith('A.') and 'bertindih' in text and 'skema' in text
    assert reviewed_language_note('Lembing ke tanah. A. tercacak B. tercucuk C. terpacak', '') is None


def test_unattested_derivative_is_not_declared_valid_or_nonexistent():
    from api.language_assistance import reviewed_language_note
    note=reviewed_language_note('Adakah perkataan mentakafulkan betul bagi menggantikan menginsuranskan?', 'Takaful ialah insurans yang berdasarkan asas dan hukum agama Islam.')
    assert note and 'belum dapat mengesahkan' in note and 'mengikut konteks' in note
    assert 'tidak wujud' not in note


def test_surface_exercise_discloses_typo_and_answers_every_part():
    from api.language_assistance import prepare_language_question, reviewed_surface_choices
    q='Pilih ayat yang betul. 1.Mengelap kipas para bilah atau di bilah. 2. Menampal gambar pada dinding atau di dinding. 3. Menulis pada papan putih atau di papan putih.'
    fixed,notice=prepare_language_question(q)
    assert fixed==q and 'kabur' in notice and 'para bilah' in fixed
    result=reviewed_surface_choices(fixed,'Ayat yang gramatis ialah menulis pada papan putih. Menampal boleh bermaksud merekatkan sesuatu pada sesuatu.')
    assert result and all(w in result for w in ('1.','2.','3.','pada dinding','pada papan putih','kabur'))
    assert reviewed_surface_choices(fixed,'') is None
