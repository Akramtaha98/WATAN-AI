"""Regressions for missing explanations and cross-category document leakage."""
import asyncio
from unittest.mock import AsyncMock
import pytest
from api.intent_reranker import PASSPORT_SOURCE, parse_passport_sections, select_passport_sections
from api.post_processor import (complete_official_answer, reviewed_comparison_examples,
    validate_task_alignment, ResponseValidationError, authoritative_context, validate_and_clean_response)
from api.system_prompts import task_contract
from api.grounding import reviewed_rules
from api.main import ChatRequest
from api.provided_context import passage_task
from tests.test_production_backend import service, Model


def sections():
    groups={
        'a':('18 Tahun &amp; Ke Atas',[('Lahir Dalam Negara','MyKad asal.'),('Lahir Luar Negara','MyKad asal.'),('Pegawai dan Anggota Tentera','MyTentera asal.'),('Pegawai dan Anggota Polis','Kad pengenalan polis.')]),
        'b':('Di Bawah 18 Tahun',[('Lahir Dalam Negara','Sijil kelahiran asal.'),('Lahir Luar Negara','Borang W asal.'),('Pemohon Adalah Anak Angkat','Sijil pengangkatan.')]),
        'c':('Keadaan Khusus',[('Pemohon Berumur 60 Tahun dan Ke Atas (Warga Emas)','MyKad asal.')]),
        'd':('Pengecualian / OKU',[('Orang Kurang Upaya (OKU)','Kad OKU.')]),
    }
    markup=''.join(f'<button>KATEGORI {letter.upper()} {label}</button>' for letter,(label,_) in groups.items())
    for letter,(_,items) in groups.items():
        markup+=f'<div id="content-{letter}">'
        for heading,item in items:
            markup+=f'<div><h3>{heading}</h3><p>Hanya bagi kategori ini.</p><ul><li>a) {item}</li><li>b) Pasport terdahulu (Pembaharuan)</li></ul><p>Dokumen tambahan jika diperlukan.</p></div>'
        markup+='</div>'
    return parse_passport_sections(markup)


def test_explanation_and_exact_example_count_are_both_preserved():
    q="Terangkan perbezaan 'ialah' dan 'adalah', kemudian berikan dua contoh bagi setiap satu."
    contexts=[{'id':f'reviewed-{i}','kind':'rule','snippet':text,'title':title,'url':url}
              for i,(title,text,url) in enumerate(reviewed_rules(q))]
    answer=reviewed_comparison_examples(q,contexts)
    assert answer and 'frasa nama' in answer and 'hadir' in answer
    assert len([l for l in answer.splitlines() if l[:1].isdigit()])==4
    validate_task_alignment(q,answer)
    assert validate_and_clean_response(answer,authoritative_context(contexts))==answer
    examples_only='\n'.join(l for l in answer.splitlines() if l[:1].isdigit())
    with pytest.raises(ResponseValidationError,match='Explanation'):
        validate_task_alignment(q,examples_only)
    assert task_contract('Berikan dua contoh bagi ialah dan adalah.').explanation


def test_adult_first_application_does_not_include_children_renewal_or_specials():
    q='Senaraikan dokumen pasport Malaysia dewasa kali pertama, bukan pembaharuan.'
    chosen=select_passport_sections(q,sections())
    assert not chosen.clarification and len(chosen.contexts)==2
    answer=complete_official_answer(chosen.contexts)
    assert answer and answer.count('MyKad asal')==1
    assert all(term not in answer for term in ('Pembaharuan','Di Bawah 18','MyTentera','Kad OKU','Sijil kelahiran'))
    assert 'Dokumen tambahan jika diperlukan.' in answer and 'Hanya bagi kategori ini.' in answer
    again=select_passport_sections(q,chosen.contexts)
    assert again.contexts==chosen.contexts  # validation rebuilds exactly the same subset


@pytest.mark.parametrize('profile,required,forbidden',[
 ('dewasa lahir luar negara kali pertama','MyKad','Lahir Dalam Negara'),
 ('kanak-kanak lahir dalam negara kali pertama','Sijil kelahiran','Borang W'),
 ('bawah 18 tahun lahir luar negara kali pertama','Borang W','Sijil kelahiran'),
 ('tentera pembaharuan','MyTentera','Lahir Dalam Negara'),
 ('polis pembaharuan','pengenalan polis','MyTentera'),
 ('berumur 65 tahun kali pertama','Warga Emas','Di Bawah 18'),
 ('OKU kali pertama','Kad OKU','MyTentera'),
 ('kanak-kanak anak angkat kali pertama','Sijil pengangkatan','Borang W'),
])
def test_applicant_scope_uses_source_headings(profile,required,forbidden):
    chosen=select_passport_sections('Senaraikan dokumen pasport Malaysia '+profile,sections())
    answer=complete_official_answer(chosen.contexts)
    assert not chosen.clarification and answer and required in answer and forbidden not in answer
    if 'pembaharuan' in profile:assert '(Pembaharuan)' in answer


@pytest.mark.parametrize('profile',[
 '', 'dewasa', 'kali pertama', 'dewasa kali pertama dan pembaharuan',
 'dewasa kanak-kanak kali pertama', 'pelajar 21 tahun kali pertama',
 'OKU tentera kali pertama', 'bukan dewasa kali pertama',
])
def test_missing_or_conflicting_category_asks_not_guesses(profile):
    chosen=select_passport_sections('Senaraikan dokumen pasport Malaysia '+profile,sections())
    assert chosen.clarification and not chosen.contexts


def test_unequal_birth_lists_need_clarification_and_original_qualifiers_stay():
    rows=sections()
    rows[1]['snippet']=str(rows[1]['snippet']).replace('MyKad asal.','Borang kelahiran luar negara.')
    chosen=select_passport_sections('Senaraikan dokumen pasport Malaysia dewasa kali pertama.',rows)
    assert 'lahir' in chosen.clarification and not chosen.contexts
    chosen=select_passport_sections('Senaraikan dokumen pasport Malaysia dewasa lahir dalam negara kali pertama.',rows)
    assert len(chosen.contexts)==1
    chosen.contexts[0]['snippet']=str(chosen.contexts[0]['snippet']).replace('MyKad asal.','Bayaran RM999.')
    assert complete_official_answer(chosen.contexts) is None


def test_selected_list_not_approved_if_unregistered_source():
    rows=sections();rows[0]['url']='https://example.org/passport'
    assert not select_passport_sections('Dokumen pasport Malaysia dewasa kali pertama.',rows).contexts


def test_public_chat_preserves_category_clarification_instead_of_generic_refusal(monkeypatch):
    fetch=AsyncMock(return_value=sections())
    monkeypatch.setattr('api.main.fetch_passport_sections',fetch)
    svc=service(Model())
    svc._retrieve_general=AsyncMock(side_effect=AssertionError('Do not replace category clarification with unrelated retrieval'))
    result=asyncio.run(svc.chat(ChatRequest(question='Senaraikan dokumen pasport Malaysia.')))
    assert result.intent=='clarify' and 'kali pertama atau pembaharuan' in result.answer
    assert result.insufficient_context and not result.contexts and not svc.llm.calls


@pytest.mark.parametrize('label',['Berita','Artikel','Wikipedia','Dokumen'])
def test_malay_external_passage_labels_are_reading_tasks(label):
    task=passage_task(f'{label}: Perpustakaan dibuka pada hari Rabu. Soalan: Bilakah perpustakaan dibuka?')
    assert task and 'Rabu' in task.passage and 'Bilakah' in task.question


def test_out_of_category_sections_cannot_pass_even_with_overconfident_checker():
    import json
    from api.main import Generated, Intent
    q='Senaraikan dokumen pasport Malaysia dewasa kali pertama.'
    rows=sections()
    raw=complete_official_answer(rows)
    approved=json.dumps({'supported':True,'source_ids':[rows[0]['id']]})
    svc=service(Model([approved]))
    result=asyncio.run(svc._validate_generated(q,Generated(raw,'official-extract-v1','official_document_sections',rows),Intent.GENERAL_KNOW_FLOW))
    assert result.insufficient and not result.contexts


def test_unmatched_special_profile_does_not_fall_through_to_unrelated_documents(monkeypatch):
    monkeypatch.setattr('api.main.fetch_passport_sections',AsyncMock(return_value=sections()[:2]))
    svc=service(Model())
    svc._retrieve_general=AsyncMock(side_effect=AssertionError('Cannot answer a missing explicit category using broad documents'))
    result=asyncio.run(svc.chat(ChatRequest(question='Senaraikan dokumen pasport Malaysia OKU kali pertama.')))
    assert result.insufficient_context and not result.contexts


def test_explicit_adult_status_removes_whole_minor_only_items_within_special_category():
    rows=sections()
    rows[-1]['snippet'] += '\nc) Sijil Kelahiran pemohon (Pemohon yang berumur di bawah 18 tahun)'
    adult=select_passport_sections('Dokumen diperlukan pasport Malaysia dewasa OKU kali pertama.',rows)
    answer=complete_official_answer(adult.contexts)
    assert answer and 'Kad OKU' in answer and 'Sijil Kelahiran' not in answer
    minor=select_passport_sections('Dokumen diperlukan pasport Malaysia OKU berumur 15 tahun kali pertama.',rows)
    assert 'Sijil Kelahiran' in complete_official_answer(minor.contexts)


def test_complete_source_list_ending_semicolon_is_not_a_truncated_sentence():
    rows=sections()
    rows[1]['snippet'] += '\nc) Cabutan sijil kelahiran selepas tiba di Malaysia;'
    q='Senaraikan dokumen pasport Malaysia dewasa lahir luar negara kali pertama.'
    chosen=select_passport_sections(q,rows)
    answer=complete_official_answer(chosen.contexts)
    assert answer and answer.endswith('Malaysia.')
    assert validate_and_clean_response(answer,authoritative_context(chosen.contexts))==answer
    from api.response_guards import clean_and_validate_response,InvalidResponse
    with pytest.raises(InvalidResponse):
        clean_and_validate_response('Ayat ini belum lengkap;')


def test_malay_count_answer_is_presented_as_a_sentence_without_allowing_foreign_counts():
    from api.output_policy import present_answer,is_malay,OUTPUT_UNAVAILABLE
    assert is_malay('24 manuskrip')
    assert present_answer('24 manuskrip.')=='Jumlah yang dinyatakan ialah 24 manuskrip.'
    assert present_answer('24 manuscripts.')==OUTPUT_UNAVAILABLE
    assert present_answer('24 وثيقة')==OUTPUT_UNAVAILABLE


@pytest.mark.parametrize('answer',[
 'Muzium menyimpan 24 manuskrip.', 'Buku diterbitkan pada tahun 2020.',
 'Pendaftaran dibuka pada hari Rabu.', 'Sebanyak 12 borang diterima.',
])
def test_short_reading_answers_are_not_rejected_for_wrong_statistical_language_label(answer):
    from api.output_policy import present_answer
    assert present_answer(answer)==answer


@pytest.mark.parametrize('answer',['The museum stores 24 manuscripts.','Registration opens on Wednesday.'])
def test_english_reading_answers_remain_blocked(answer):
    from api.output_policy import present_answer,OUTPUT_UNAVAILABLE
    assert present_answer(answer)==OUTPUT_UNAVAILABLE


@pytest.mark.parametrize('profile',['dewasa anak angkat kali pertama','anak angkat kali pertama','kanak-kanak tentera kali pertama','warga emas berumur 17 tahun kali pertama'])
def test_special_profile_does_not_override_explicit_age_or_assume_childhood(profile):
    chosen=select_passport_sections('Senaraikan dokumen pasport Malaysia '+profile,sections())
    assert not chosen.contexts and chosen.clarification and 'umur' in chosen.clarification


@pytest.mark.parametrize('query',["Apa beza ialah dan adalah? Berikan dua contoh.","Berikan huraian serta dua contoh bagi ialah dan adalah."])
def test_common_explanation_wordings_are_not_examples_only(query):
    assert task_contract(query).explanation and task_contract(query).examples


def test_request_for_official_source_is_not_an_official_passport_category():
    base='Senaraikan dokumen pasport Malaysia dewasa kali pertama.'
    plain=select_passport_sections(base,sections())
    cited=select_passport_sections(base+' Nyatakan sumber rasmi.',sections())
    assert not cited.clarification and cited.contexts==plain.contexts
    special=select_passport_sections('Senaraikan dokumen pasport rasmi Malaysia dewasa kali pertama.',sections())
    assert special.clarification and not special.contexts
