import asyncio
from api.main import Intent, route_intent, WebResult, RagService
from api.grounding import reviewed_rules
from api.post_processor import reviewed_rule_answer
from api.language_assistance import eligible_language_assistance
from api.query_contextualizer import requires_context


def test_general_sentences_with_prepositions_are_not_grammar_comparisons():
    for q in ('Apakah perbezaan pembentukan Malaysia pada 1963 dengan kemerdekaan pada 1957?',
              'Bezakan fungsi Dewan Bahasa dan Pustaka dengan Perpustakaan Negara Malaysia.',
              'Apakah perbezaan harga antara negeri Johor dengan Selangor?'):
        assert route_intent(q) is Intent.GENERAL_KNOW_FLOW
    for q in ("Apakah perbezaan 'dari' dengan 'daripada'?",'Bezakan penggunaan pada dan di.', 'Bezakan kata sendi dari dan daripada.'):
        assert route_intent(q) is Intent.DBP_GRAMMAR_FLOW


def test_reviewed_rules_are_available_beyond_exact_starter_questions():
    q="Betulkan 'keretapi', 'tanggung jawab', 'di tulis' dan 'mengulangkaji'; jelaskan mengapa kaedah ejaannya berbeza."
    rows=[{'id':f'reviewed-{i}','kind':'rule','snippet':text} for i,(_,text,_) in enumerate(reviewed_rules(q))]
    text=reviewed_rule_answer(q,rows)
    assert text and all(term in text for term in ('kereta api','Tanggungjawab','ditulis','mengulang kaji'))
    assert reviewed_rule_answer("Apakah edisi kesembilan buku 'ialah'?",rows) is None
    assert reviewed_rule_answer("Bandingkan 'ialah' dengan 'kata rekaan'.",rows) is None
    assert eligible_language_assistance(q)
    assert eligible_language_assistance("Bezakan fungsi di dalam 'di rumah' dan 'ditulis'.")
    assert not eligible_language_assistance('Apakah syarat permohonan pasport?')


def test_complete_conditional_clause_is_not_a_dangling_followup():
    assert not requires_context('Apabila berita memetik dakwaan seorang menteri tentang program, adakah petikan itu membuktikan keberkesanannya? Bezakan laporan dengan bukti bebas.')
    assert requires_context('Berikan dua contoh untuk setiap satu.')


def test_long_query_retrieval_is_recall_oriented_not_a_truth_certificate():
    q='Menurut laporan perpustakaan digital, huraikan jumlah judul, halaman dan pelan strategik yang dilaporkan.'
    hits=[WebResult('Perpustakaan digital','https://example.com/report','Jumlah judul perpustakaan digital meningkat.'),WebResult('Football','https://example.com/sport','Football today.')]
    result=RagService._relevant(q,hits)
    assert len(result)==1 and result[0].url.endswith('report')


def test_complete_spelling_evidence_precedes_model_memory():
    from tests.test_production_backend import service
    from api.main import ChatRequest, Settings, dataclasses
    svc=service();svc.s=dataclasses.replace(svc.s,language_assistance_enabled=True)
    # Model has no replies. The full reviewed rules must still answer every item.
    query="Betulkan 'keretapi', 'tanggung jawab', 'di tulis' dan 'mengulangkaji'; jelaskan mengapa kaedah ejaannya berbeza."
    response=asyncio.run(svc.chat(ChatRequest(question=query,use_cache=False)))
    assert response.model_used=='reviewed-rules-v2'
    assert all(term.casefold() in response.answer.casefold() for term in ('kereta api','tanggungjawab','ditulis','mengulang kaji'))
    assert not response.insufficient_context
    assert svc.llm.calls==[]


def test_explicit_topic_change_and_nonexample_followup_keep_their_intent():
    from api.query_contextualizer import reformulate_query
    from tests.test_contextualizer_entities import NoModel
    assert not requires_context('Sekarang abaikan topik tadi. Apakah fungsi tanda soal?')
    assert requires_context('Yang manakah tidak boleh diikuti frasa kerja?')
    history=[{'role':'user','content':"Bandingkan 'ialah' dengan 'adalah'."},
             {'role':'assistant','content':'Penjelasan tentang dua kata pemeri.'}]
    resolved=asyncio.run(reformulate_query(history,'Yang manakah tidak boleh diikuti frasa kerja?',NoModel()))
    assert 'tidak boleh diikuti frasa kerja' in resolved
    assert '"ialah", "adalah"' in resolved


def test_arabic_explicit_entities_do_not_require_missing_history():
    assert not requires_context('اشرح الفرق بين ialah و adalah مع مثال صحيح لكل منهما.')
    assert requires_context('أعط مثالين لكل منهما.')


def test_document_reference_is_not_an_administrative_document_request():
    from api.system_prompts import task_contract
    from api.intent_reranker import passport_documents_query
    assert not task_contract('Ringkaskan tujuan penerbitan berdasarkan dokumen DBP ini.').administrative
    assert task_contract('Senaraikan dokumen pasport yang diperlukan; jangan berikan takrif pasport sahaja.').documents
    assert passport_documents_query('Apakah dokumen permohonan pasport Malaysia yang diperlukan? Bezakan senarai daripada takrif pasport.')
    assert not task_contract('Apakah takrif dokumen?').administrative
    assert task_contract('ما المستندات المطلوبة لهذه الخدمة؟').documents


def test_explicit_publishers_are_bound_and_official_dbp_jendela_is_recognized():
    from api.source_policy import publisher_domains, attributed_source_query
    from api.grounding import dbp_url
    assert publisher_domains('Menurut laporan Bernama tentang PNM.')==['bernama.com']
    assert publisher_domains('Berdasarkan Wikipedia, jelaskan sejarah ini.')==['ms.wikipedia.org']
    assert attributed_source_query("Berdasarkan artikel 'Perihal Kata Pemeri', jelaskan aturannya.")
    assert not eligible_language_assistance("Berdasarkan artikel 'Perihal Kata Pemeri', jelaskan aturannya.")
    assert dbp_url('https://dewanbahasa.jendeladbp.my/2022/04/11/3186/')
    assert not dbp_url('https://jendeladbp.my.evil.example/a')
    assert not dbp_url('https://secret@dbp.gov.my/a')
    result=RagService._relevant('Ringkaskan tujuan Rampak Serantau 2023 berdasarkan dokumen. Jangan cipta bilangan peserta atau yuran.',
        [WebResult('Rampak Serantau 2023','https://dbp.gov.my/a.pdf','Petikan dokumen rasmi.')])
    assert len(result)==1
