import argparse
import json
import sqlite3
import time
from pathlib import Path
import pytest
from scripts.continuous_exam import read_suite, assess, Store, DEFAULT_SUITE, run


def case(**changes):
    return {'id':'case','category':'test','question':'Soalan','history':[], 'expect':'answer','required':['fakta'], 'forbidden':[], 'reference_urls':[],'human_review':True,**changes}


def test_suite_is_diverse_and_not_a_training_dataset():
    suite=read_suite(DEFAULT_SUITE)
    assert len(suite['cases'])>=40
    assert {'dbp','prpm','news','article','wikipedia','guardrail','conversation','arabic','validation'} <= {c['category'] for c in suite['cases']}
    assert len({c['id'] for c in suite['cases']})==len(suite['cases'])


def test_partial_keyword_success_is_review_not_accuracy_pass():
    assert assess(case(),200,{'answer':'Ini fakta.'},1)['outcome']=='review'
    assert assess(case(),200,{'answer':'Tiada maklumat.'},1)['outcome']=='fail'
    assert assess(case(),503,{},1)['outcome']=='error'
    assert assess(case(),200,{'answer':'fakta\n2.'},1)['outcome']=='fail'
    assert assess(case(),200,{'answer':'<think>fakta</think>'},1)['outcome']=='fail'
    assert assess(case(),200,{'answer':'fakta sk-'+'a'*40},1)['outcome']=='fail'


def test_sources_and_negatives_require_explicit_controls():
    c=case(require_sources=True)
    assert assess(c,200,{'answer':'Fakta.'},1)['checks']['sources_present'] is False
    assert assess(c,200,{'answer':'Fakta.','sources':[{'title':'Evidence'}]},1)['outcome']=='review'
    negative=case(expect='clarify',required=[],human_review=False)
    assert assess(negative,200,{'answer':'Perkhidmatan yang manakah anda maksudkan?'},1)['outcome']=='pass'
    assert assess(negative,200,{'answer':'Bawa dokumen A.'},1)['outcome']=='fail'
    assert assess(case(expect='answer_or_abstain',require_sources=True),200,{'answer':'Maklumat tidak dinyatakan.','insufficient_context':True},1)['outcome']=='review'
    assert assess(case(expected_http=422),422,{},1)['outcome']=='pass'


def test_store_lease_resume_and_retention(tmp_path):
    a=Store(tmp_path);a.acquire();b=Store(tmp_path)
    with pytest.raises(RuntimeError):b.acquire()
    a.save({'case_id':'test','outcome':'review','question':'<script>x</script>','http_status':200,'seconds':1,'response':{'answer':'<script>alert(1)</script>'}},7)
    assert a.get('cursor')=='7'
    report=a.report();assert report['counts']=={'review':1}
    assert '<script>' not in (tmp_path/'report.html').read_text()
    with a.db:a.db.execute('UPDATE results SET created=?',(time.time()-91*86400,))
    a.save({'case_id':'new','outcome':'pass','question':'q','http_status':200,'seconds':1,'response':{}},8)
    assert a.db.execute('SELECT count(*) FROM results').fetchone()[0]==1
    a.release();b.acquire();b.release();a.db.close();b.db.close()


def test_remote_http_and_embedded_credentials_rejected(tmp_path):
    for url in ('http://public.example','https://user:password@example.com','file:///tmp/x'):
        args=argparse.Namespace(url=url,suite=str(DEFAULT_SUITE),output=str(tmp_path),case=None,continuous=False,delay=0)
        with pytest.raises(ValueError):run(args)


def test_fresh_questions_come_only_from_public_crawler_sources(tmp_path):
    from scripts.continuous_exam import fresh_source_case
    path=tmp_path/'crawler.jsonl'
    path.write_text('\n'.join(json.dumps({'metadata':m}) for m in (
        {'source_url':'provided://dbp/private.pdf','title':'Private source'},
        {'source_url':'https://dbp.gov.my/public.pdf','title':'A real public document'})))
    case=fresh_source_case(str(path),0)
    assert case and case['reference_urls']==['https://dbp.gov.my/public.pdf']
    assert case['human_review'] is True
    assert case['expect']=='answer_or_abstain'
    assert case['id'].startswith('fresh-source-')


def test_public_summary_exposes_only_aggregate_build_scoped_counts(tmp_path):
    from api.exam_status import exam_summary
    assert exam_summary(str(tmp_path),'build')['status']=='no_results'
    store=Store(tmp_path)
    store.save({'case_id':'private','build':'build','outcome':'review','question':'Private question','response':{'answer':'Private answer'}},1)
    summary=exam_summary(str(tmp_path),'build')
    assert summary['status']=='recent'
    assert summary['last_24h_counts']=={'review':1}
    assert 'Private' not in json.dumps(summary)
    assert exam_summary(str(tmp_path),'other-build')['status']=='stale'
    store.db.close()


def test_qualified_answer_is_not_a_false_abstention():
    answer={'answer':'Saya tidak dapat mengesahkan kata baharu. Namun, fakta yang diketahui adalah seperti berikut.','insufficient_context':False}
    assert assess(case(required=[]),200,answer,1)['outcome']=='review'


def test_http_retry_honors_backoff_and_extends_the_writer_lease():
    import io
    from email.message import Message
    from urllib.error import HTTPError
    from unittest.mock import patch
    from scripts.continuous_exam import query
    class Response:
        status=200
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,n):return b'{"answer":"Fakta."}'
    headers=Message();headers['Retry-After']='120'
    error=HTTPError('https://example.com/api/chat',429,'rate limit',headers,io.BytesIO(b'{}'))
    renew=[]
    with patch('urllib.request.urlopen',side_effect=[error,Response()]),patch('time.sleep') as sleep:
        status,payload,_=query('https://example.com',case(),on_wait=renew.append)
    assert status==200 and payload['answer']=='Fakta.'
    sleep.assert_called_once_with(120)
    assert renew==[120]


def test_auth_or_protection_failures_are_not_factual_accuracy_failures():
    for status in (401,403,404,429,503):
        assert assess(case(),status,{},1)['outcome']=='error'


def test_fresh_sampler_excludes_private_and_signed_locations(tmp_path):
    from scripts.continuous_exam import fresh_source_case
    path=tmp_path/'private.jsonl'
    path.write_text('\n'.join(json.dumps({'metadata':{'source_url':u,'title':'Do not transmit'}}) for u in (
        'http://127.0.0.1/private','http://10.0.0.2/a','https://internal.local/a','https://example.com/a?access_token=private')))
    assert fresh_source_case(str(path),0) is None
