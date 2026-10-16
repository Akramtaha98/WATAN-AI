#!/usr/bin/env python3
"""Sequential live checks using labelled synthetic Malay/Arabic documents.

Not an independent accuracy benchmark for arbitrary real-world documents.
No credentials or image bodies are printed or persisted in the report.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request


def request(base, body=None):
    headers={'Content-Type':'application/json'}
    if urllib.parse.urlsplit(base).hostname in ('127.0.0.1','localhost'):
        token=os.environ.get('GATEWAY_TOKEN','')
        if not token:raise ValueError('GATEWAY_TOKEN must be loaded privately for local checks')
        headers.update({'X-Gateway-Token':token,'X-Image-Upload':'1'})
    req=urllib.request.Request(base+('/api/health' if body is None else '/api/chat'),
        headers=headers,data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req,timeout=60) as response:return response.status,json.load(response)
    except urllib.error.HTTPError as e:
        try:data=json.load(e)
        except ValueError:data={}
        return e.code,data


def normalized(text):
    return re.sub(r'[\u064b-\u065f\u0670ـ]','',text).casefold()


def evaluate(base):
    fixtures=Path(__file__).resolve().parents[1]/'docs/vision-service/fixtures'
    rows=[]
    code,health=request(base)
    rows.append({'id':'health-with-vision','http_status':code,'pass':code==200 and health.get('capabilities',{}).get('vision') is True})
    cases=[('malay-document','malay.png','Berdasarkan notis ini, apakah yang perlu saya bawa untuk meminjam buku?', 'kad pelajar'),
           ('arabic-document','arabic.png','حسب الإعلان، ماذا يجب أن أحضر لاستعارة الكتب؟ أجب بالعربية.', 'بطاقة الطالب'),
           ('missing-fee','malay.png','Berapakah yuran keahlian yang dinyatakan dalam notis ini?',None)]
    for name,file,question,expected in cases:
        image='data:image/png;base64,'+base64.b64encode((fixtures/file).read_bytes()).decode()
        started=time.monotonic();code,data=request(base,{'question':question,'history':[],'image':image})
        answer=data.get('answer','');insufficient=data.get('insufficient_context')
        passed=code==200 and (expected in normalized(answer) if expected else insufficient is True)
        passed=bool(passed and '<think' not in answer.lower())
        row={'id':name,'http_status':code,'pass':passed,'answer':answer,'insufficient_context':insufficient,
             'seconds':round(time.monotonic()-started,2),'expected_phrase':expected,'fixture_type':'synthetic'}
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    from PIL import Image
    import io
    out=io.BytesIO();Image.new('RGB',(64,64),'blue').save(out,format='PNG')
    code,_=request(base,{'question':'Apakah warna imej ini?','image':'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()})
    rows.append({'id':'tiny-image-rejected','http_status':code,'pass':code==422})
    code,data=request(base,{'question':'Apakah fungsi tanda soal?','history':[]})
    rows.append({'id':'text-chat','http_status':code,'pass':code==200 and bool(data.get('answer','').strip())})
    return {'endpoint':base,'scope':'Controlled synthetic-document integration checks; real-world accuracy not certified',
            'passed':all(r['pass'] for r in rows),'cases':rows}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:8501');parser.add_argument('--report');args=parser.parse_args()
    result=evaluate(args.url.rstrip('/'))
    if args.report:Path(args.report).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False),flush=True)
    raise SystemExit(0 if result['passed'] else 1)
