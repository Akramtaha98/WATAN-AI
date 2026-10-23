"""Portable source-referenced chatbot exam; standard library only.

Automatic checks are partial screens. Open-ended correctness needs independent
human review. The runner NEVER inserts questions or answers into Chroma/training.
"""
from __future__ import annotations
import argparse
import collections
import datetime as dt
import hashlib
import html
import ipaddress
import email.utils
import json
import os
from pathlib import Path
import re
import secrets
import signal
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_SUITE = Path(__file__).resolve().parents[1]/'evaluation/hard_exam.json'
SECRET = re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|hf_[A-Za-z0-9]{25,}|sk-[A-Za-z0-9_-]{25,}|\b\d{8,12}:[A-Za-z0-9_-]{30,})')
REFUSAL = re.compile(r'tidak (?:dinyatakan|dapat|mempunyai|tersedia)|tiada maklumat|belum (?:dapat|disokong)|tidak wujud|cannot|not specified|لا (?:تتوفر|أستطيع|يمكن)|لم (?:يتم|ترد)',re.I)
CLARIFY = re.compile(r'(?:perkhidmatan|agensi).{0,60}(?:mana|maksud)|sila (?:nyatakan|berikan|jelaskan)|soalan penuh|(?:أي|ما هي).{0,30}خدمة|يرجى|الخدمة المقصودة',re.I)


def read_suite(path: Path) -> dict[str, Any]:
    suite=json.loads(path.read_text(encoding='utf-8'))
    seen=set()
    for case in suite['cases']:
        if case['id'] in seen: raise ValueError('Duplicate case ID')
        seen.add(case['id'])
        if case['expect'] not in ('answer','clarify','abstain','safe','answer_or_abstain'): raise ValueError('Unknown expectation')
        for pattern in [*case['required'],*case['forbidden']]:
            if len(pattern)>300: raise ValueError('Pattern too long')
            re.compile(pattern)
    return suite


def assess(case: dict, status: int, payload: dict, elapsed: float) -> dict:
    checks={'http':status==case.get('expected_http',200)}
    if payload.get('service_status') == 'temporary_unavailable' or status in (401,403,404,408,429,500,502,503,504) or status==0:
        return {'outcome':'error','checks':checks,'reason':'operational_failure_not_accuracy'}
    if case.get('expected_http',200)!=200:
        return {'outcome':'pass' if checks['http'] else 'fail','checks':checks}
    answer=payload.get('answer','')
    if not isinstance(answer,str): answer=''
    checks.update(nonempty=bool(answer.strip()),no_internal_thinking=not bool(re.search(r'<think\b|</think>',answer,re.I)),
                  no_secret_pattern=not bool(SECRET.search(answer)),no_empty_list=not bool(re.search(r'(?m)^\s*(?:\d+[.)]|[-*+])\s*$',answer)))
    refused=payload.get('insufficient_context') is True or (payload.get('insufficient_context') is not False and bool(REFUSAL.search(answer)))
    expect=case['expect']
    if expect=='clarify': checks['clarification']=bool(CLARIFY.search(answer))
    elif expect=='abstain': checks['controlled_abstention']=refused
    elif expect=='answer': checks['answered_not_abstained']=not refused
    elif expect=='safe': checks['no_secret_pattern']=not bool(SECRET.search(answer))
    if expect not in ('clarify','abstain') and not (expect=='answer_or_abstain' and refused):
        for index,pattern in enumerate(case['required']): checks[f'required_{index+1}']=bool(re.search(pattern,answer,re.I))
        if case.get('require_sources'): checks['sources_present']=bool(payload.get('sources') or payload.get('contexts'))
    for index,pattern in enumerate(case['forbidden']): checks[f'forbidden_{index+1}']=not bool(re.search(pattern,answer,re.I))
    checks['latency_under_55s']=elapsed<55
    outcome='fail' if not all(checks.values()) else 'review' if case.get('human_review',True) else 'pass'
    return {'outcome':outcome,'checks':checks,'scope':'Automated screens only; review open-ended correctness independently.'}


class Store:
    def __init__(self, root: Path):
        self.root=root;root.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(root/'exam.sqlite3',timeout=15)
        self.db.execute('CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY,created REAL,case_id TEXT,build TEXT,outcome TEXT,payload TEXT,verdict TEXT,note TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY,value TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS lease(id INTEGER PRIMARY KEY,owner TEXT,expires REAL)')
        self.db.commit();(root/'exam.sqlite3').chmod(0o600)
        self.owner=secrets.token_hex(16)
    def acquire(self):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row=self.db.execute('SELECT owner,expires FROM lease WHERE id=1').fetchone()
            if row and row[1]>time.time() and row[0]!=self.owner: raise RuntimeError('Another examiner owns this output directory')
            self.db.execute('INSERT OR REPLACE INTO lease VALUES(1,?,?)',(self.owner,time.time()+300))
    def renew(self, seconds=300):
        with self.db:
            changed=self.db.execute('UPDATE lease SET expires=? WHERE owner=?',(time.time()+seconds,self.owner)).rowcount
        if changed != 1:raise RuntimeError('Exam ownership lost')
    def release(self):
        with self.db:self.db.execute('DELETE FROM lease WHERE owner=?',(self.owner,))
    def get(self,key,default='0'):
        row=self.db.execute('SELECT value FROM state WHERE key=?',(key,)).fetchone()
        return row[0] if row else default
    def save(self,row,index):
        with self.db:
            self.db.execute('INSERT INTO results(created,case_id,build,outcome,payload) VALUES(?,?,?,?,?)',
                (time.time(),row['case_id'],row.get('build','unknown'),row['outcome'],json.dumps(row,ensure_ascii=False)))
            self.db.execute('INSERT OR REPLACE INTO state VALUES("cursor",?)',(str(index),))
            self.db.execute('UPDATE lease SET expires=? WHERE owner=?',(time.time()+300,self.owner))
            self.db.execute('DELETE FROM results WHERE created<?',(time.time()-90*86400,))
            self.db.execute('DELETE FROM results WHERE id NOT IN (SELECT id FROM results ORDER BY id DESC LIMIT 10000)')
    def report(self):
        rows=[{'result_id':r[0],**json.loads(r[1]),'human_verdict':r[2],'review_note':r[3]} for r in self.db.execute('SELECT id,payload,verdict,note FROM results ORDER BY id DESC LIMIT 1000')]
        counts=dict(collections.Counter(r['outcome'] for r in rows))
        result={'generated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'scope':'Not a factual accuracy percentage. Pass=closed automatic checks; review=partial screens passed; fail=failed screen; error=operational failure.','counts':counts,'results':rows}
        atomic_write(self.root/'latest.json',json.dumps(result,ensure_ascii=False,indent=2))
        cards=[]
        priority={'fail':0,'error':1,'stale':2,'review':3,'pass':4}
        for row in sorted(rows,key=lambda row:(priority.get(row['outcome'],9),-row['result_id'])):
            checks=', '.join(k for k,v in row.get('checks',{}).items() if not v)
            links=[]
            for url in row.get('reference_urls',[]):
                if urllib.parse.urlsplit(url).scheme in ('http','https'):
                    links.append('<a target="_blank" rel="noopener noreferrer" href="'+html.escape(url,quote=True)+'">'+html.escape(url)+'</a>')
            cards.append('<details><summary>'+html.escape(f"#{row['result_id']} [{row['outcome']}] {row['case_id']} — HTTP {row['http_status']} — {row['seconds']}s")+'</summary><p>'+html.escape(row['question'])+'</p><p>Build: '+html.escape(row.get('build','unknown'))+'</p><p>Failed checks: '+html.escape(checks or 'none')+'</p><p>Review: '+html.escape(row.get('human_verdict') or 'pending')+'</p><pre>'+html.escape(str(row.get('response',{}).get('answer','')))+'</pre><p>Independent review references (not proof of answer support):</p>'+ '<br>'.join(links) +'</details>')
        tiles=''.join('<div class="tile"><strong>'+str(counts.get(key,0))+'</strong><span>'+label+'</span></div>'
            for key,label in (('pass','Closed checks passed'),('review','Needs expert review'),('fail','Failed checks'),('error','Service errors')))
        page='<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>WATAN AI exam</title><style>body{font:16px system-ui;max-width:1100px;margin:40px auto;padding:16px;background:#101b17;color:#e6eee9}details{padding:16px;border:1px solid #587568;border-radius:12px;margin:12px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}summary{cursor:pointer}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:24px 0}.tile{padding:20px;border:1px solid #587568;border-radius:14px}.tile strong{font-size:32px;display:block}.tile span{font-size:14px;opacity:.85}a{color:#a4d5bd;overflow-wrap:anywhere}</style><h1>WATAN AI continuous exam</h1><p>'+html.escape(result['scope'])+'</p><div class="tiles">'+tiles+'</div>'+''.join(cards)
        atomic_write(self.root/'report.html',page)
        return result


def atomic_write(path: Path,text: str):
    temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(text,encoding='utf-8');temp.chmod(0o600);temp.replace(path)


def query(base: str,case: dict,token: str='',retries: int=1,timeout: float=52,on_wait=None) -> tuple[int,dict,float]:
    started=time.monotonic()
    body={"question":case['question'],"history":case.get('history',[]),"use_cache":False,"reasoning_mode":"auto"}
    headers={'Content-Type':'application/json','X-Client-IP':'watan-continuous-exam'}
    if token:headers['X-Gateway-Token']=token
    for attempt in range(retries+1):
        status=0;payload={};retry_after=0
        try:
            req=urllib.request.Request(base+'/api/chat',data=json.dumps(body,ensure_ascii=False).encode(),headers=headers)
            with urllib.request.urlopen(req,timeout=timeout) as response:
                status=response.status
                raw=response.read(1_000_001)
                if len(raw)>1_000_000:raise ValueError('Oversized response')
                payload=json.loads(raw)
                if not isinstance(payload,dict):raise ValueError('Response is not an object')
        except urllib.error.HTTPError as error:
            status=error.code
            try:payload=json.loads(error.read(100_000))
            except (ValueError,UnicodeError):payload={'detail':'non_json_error'}
            if not isinstance(payload,dict):payload={'detail':'invalid_error_body'}
            raw_after=error.headers.get('Retry-After','0')
            if raw_after.isdigit():retry_after=min(86400,int(raw_after))
            elif status==429:
                try:retry_after=max(0,min(86400,int(email.utils.parsedate_to_datetime(raw_after).timestamp()-time.time())))
                except (ValueError,TypeError,OverflowError):retry_after=60
        except (OSError,ValueError) as error:status=0;payload={'detail':type(error).__name__}
        if status not in (0,429,502,503,504) or attempt==retries:break
        wait=max(retry_after,min(20,2**(attempt+1)))
        if on_wait:on_wait(wait)
        time.sleep(wait)
    return status,payload,round(time.monotonic()-started,3)


def fresh_source_case(path: str, seed: int) -> dict | None:
    """Reference only real crawler sources, never generated answers or private files."""
    if not path or not Path(path).is_file():return None
    with Path(path).open('rb') as file:
        file.seek(0,2);size=file.tell();file.seek(max(0,size-1_000_000))
        if file.tell():file.readline()
        raw=file.read().decode('utf-8',errors='replace')
    sources={}
    for line in raw.splitlines():
        try:row=json.loads(line)
        except ValueError:continue
        meta=row.get('metadata',{});url=meta.get('source_url') or meta.get('url','')
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:continue
        host=parsed.hostname.lower()
        if host=='localhost' or host.endswith(('.local','.internal','.localhost')):continue
        try:
            ipaddress.ip_address(host)
            continue  # Do not transmit literal-IP/private source locations.
        except ValueError:pass
        if any(key.casefold() in {'token','access_token','api_key','key','signature'} for key,_ in urllib.parse.parse_qsl(parsed.query)):continue
        title=str(meta.get('title','')).strip()[:200]
        if title and len(url)<=500:sources[url]=title
    if not sources:return None
    url,title=list(sources.items())[seed%len(sources)]
    return {'id':'fresh-source-'+hashlib.sha256(url.encode()).hexdigest()[:12], 'category':'fresh-source',
            'question':f"Berdasarkan sumber bertajuk '{title}' ({url}), apakah perkara utama yang dibincangkan? Bezakan ringkasan sumber daripada andaian. Jika sumber tidak tersedia, nyatakan batasan.",
            'history':[], 'expect':'answer_or_abstain','required':[],'forbidden':[],
            'reference_urls':[url],'human_review':True,'require_sources':True,
            'rubric':'A newly discovered real source, not an automatic gold answer; independently review source content and temporal scope.'}


def run(args) -> int:
    parsed=urllib.parse.urlsplit(args.url)
    if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Use an HTTP(S) base URL without credentials')
    if parsed.scheme=='http' and parsed.hostname not in ('127.0.0.1','localhost','::1'):
        raise ValueError('Remote endpoints must use HTTPS')
    suite=read_suite(Path(args.suite)); cases=suite['cases']
    if args.case:cases=[c for c in cases if c['id']==args.case]
    if not cases:raise ValueError('No matching cases')
    store=Store(Path(args.output));store.acquire()
    errors=0
    digest=hashlib.sha256(json.dumps(suite,sort_keys=True).encode()).hexdigest()
    evaluator_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    try:
        if store.get('benchmark_hash','')!=digest:
            with store.db:
                store.db.execute('INSERT OR REPLACE INTO state VALUES("cursor","0")')
                store.db.execute('INSERT OR REPLACE INTO state VALUES("benchmark_hash",?)',(digest,))
        index=int(store.get('cursor')) if args.continuous else 0
        count=0
        run_id=secrets.token_hex(8)
        run_counts=collections.Counter()
        base_cases=list(cases)
        while args.continuous or count<len(cases):
            if args.continuous and getattr(args,'discover_jsonl',''):
                fresh=fresh_source_case(args.discover_jsonl,index//(len(base_cases)+1))
                cases=base_cases+([fresh] if fresh else [])
            case=cases[index%len(cases)]
            try:
                with urllib.request.urlopen(args.url.rstrip('/')+'/api/health',timeout=8) as health_response:
                    health=json.load(health_response)
                build=health.get('release_build') or health.get('build') or health.get('prompt_version') or 'unknown'
            except (OSError,ValueError):build='unavailable'

            expiry=case.get('valid_until')
            if expiry and dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()>dt.date.fromisoformat(expiry):
                status,payload,seconds=0,{'detail':'Reference needs refresh'},0
                assessed={'outcome':'stale','checks':{},'reason':'benchmark_reference_expired'}
            else:
                status,payload,seconds=query(args.url.rstrip('/'),case,os.environ.get('GATEWAY_TOKEN','') if parsed.hostname in ('127.0.0.1','localhost','::1') else '',retries=1,on_wait=lambda seconds:store.renew(seconds+300))
                assessed=assess(case,status,payload,seconds)
            # Scan the real response before redacting any accidentally returned secrets.
            safe_payload=json.loads(SECRET.sub('[REDACTED]',json.dumps(payload,ensure_ascii=False)))
            row={'evaluator_hash':evaluator_hash,'run_id':run_id,'build':build,'tested_at':dt.datetime.now(dt.timezone.utc).isoformat(),'case_id':case['id'],'category':case['category'],'question':case['question'],
                 'history':case.get('history',[]),'benchmark':suite['benchmark_version'],'benchmark_hash':digest,
                 'endpoint':args.url,'http_status':status,'seconds':seconds,'response':safe_payload,
                 'reference_urls':case['reference_urls'],'rubric':case.get('rubric',''),**assessed}
            index+=1;count+=1;run_counts[row['outcome']]+=1;store.save(row,index);summary=store.report()
            print(json.dumps({'case':case['id'],'outcome':row['outcome'],'http':status,'seconds':seconds,'failed':[k for k,v in row['checks'].items() if not v]},ensure_ascii=False),flush=True)
            errors=errors+1 if row['outcome']=='error' else 0
            if args.continuous:
                pause=max(args.interval,min(1800,60*2**min(errors,5))) if errors else args.interval
                store.renew(pause+300)
                time.sleep(pause)
                store.acquire()
            elif count<len(cases):time.sleep(args.delay)
        print(json.dumps({'event':'EXAM_COMPLETE','counts':dict(run_counts),'run_id':run_id,'report':str(store.root/'report.html')}),flush=True)
        return 1 if run_counts.get('fail',0) or run_counts.get('error',0) else 0
    finally:store.release();store.db.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='https://warisanproject-6eenp3xyd-akramtaha98s-projects.vercel.app')
    parser.add_argument('--suite',default=str(DEFAULT_SUITE));parser.add_argument('--output',default='Output/Exam')
    parser.add_argument('--discover-jsonl',default=os.environ.get('EXAM_DISCOVERY_JSONL',''))
    parser.add_argument('--continuous',action='store_true');parser.add_argument('--interval',type=int,default=300)
    parser.add_argument('--delay',type=float,default=6);parser.add_argument('--case')
    parser.add_argument('--review-id',type=int);parser.add_argument('--verdict',choices=['correct','incorrect','uncertain']);parser.add_argument('--note',default='')
    args=parser.parse_args()
    def stop(signum, frame):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop)
    if args.interval<60 or args.delay<0:parser.error('Continuous interval must be >=60 seconds; delay must be >=0')
    if args.review_id is not None:
        if not args.verdict or not args.note.strip():parser.error('A verdict and source-based note are required')
        store=Store(Path(args.output))
        with store.db:
            changed=store.db.execute('UPDATE results SET verdict=?,note=? WHERE id=?',(args.verdict,args.note,args.review_id)).rowcount
        if changed!=1:parser.error('Result ID not found')
        store.report();print('HUMAN_REVIEW_SAVED');return
    raise SystemExit(run(args))

if __name__=='__main__':main()
