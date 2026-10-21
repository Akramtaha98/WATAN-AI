"""Integration: verified patches precede generation but never defeat query scope."""
import asyncio
import json
from unittest.mock import patch, AsyncMock
from api.main import RagService, Settings, SemanticCache, RuleStore, KnowledgeGraph, ChatRequest


def svc():
    return RagService(Settings(web_search_enabled=False,cache_path='',rules_path='',kg_path=''),None,None,
        SemanticCache(5,.92,100),RuleStore(''),KnowledgeGraph(''),None,None)


def test_exact_verified_patch_precedes_model_and_hides_inline_links():
    record={'corrected_response':'Tanda soal digunakan pada akhir ayat tanya.\n\nRujukan: https://prpm.dbp.gov.my/'}
    with patch('api.main.lookup_verified_correction',return_value=record) as lookup:
        result=asyncio.run(svc().chat(ChatRequest(question='Apakah fungsi tanda soal?')))
    assert lookup.call_count==1
    assert result.retrieval_source=='approved_feedback'
    assert result.insufficient_context is False
    assert result.cached is False
    assert 'https://' not in result.answer


def test_ambiguous_service_still_clarifies_before_patch_lookup():
    with patch('api.main.lookup_verified_correction') as lookup:
        result=asyncio.run(svc().chat(ChatRequest(question='Apakah syarat perkhidmatan ini?')))
    lookup.assert_not_called()
    assert result.intent=='clarify'


def test_supplied_passage_uses_its_own_evidence_not_a_global_correction():
    with patch('api.main.lookup_verified_correction') as lookup, patch('api.main.answer_passage',new=AsyncMock(return_value=('Perpustakaan dibuka pada pukul lapan pagi.','test',False))):
        result=asyncio.run(svc().chat(ChatRequest(question='Menurut petikan, bilakah perpustakaan dibuka?',context='Perpustakaan dibuka pada pukul lapan pagi.')))
    lookup.assert_not_called()
    assert result.retrieval_source=='user_passage'
