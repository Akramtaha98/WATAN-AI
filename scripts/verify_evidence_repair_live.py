"""Bounded repair probes. No feedback submission, database ingestion or training."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

CASES=[
 ('news-passage','Petikan berita: Majlis itu berlangsung di Melaka pada hari Selasa. Seramai 40 orang guru menghadirinya. Berdasarkan petikan sahaja, di manakah majlis berlangsung dan berapakah jumlah guru yang hadir?', ['Melaka','40'], []),
 ('complete-correction','Betulkan semua kesalahan dalam ayat ini dan jelaskan pembetulannya: Borang itu di ambil oleh Ali lalu di hantar ke pada gurunya.', ['diambil','dihantar','kepada'], ['huruf.*s di antara']),
 ('whiteboard-correction','Betulkan ayat berikut tanpa menambah fakta: Siti di minta menulis di papan putin.', ['diminta','putih'], []),
 ('article-phrase',"Berdasarkan artikel 'Perihal Kata Pemeri', mengapa warna putih boleh hadir selepas 'ialah' dalam frasa nama? Bezakan kepala frasa dengan penerang.", ['warna','inti|kepala','putih','penerang'], ['Ali ialah seorang guru']),
 ('unattested-word',"Adakah 'mentakafulkan' boleh menggantikan menginsuranskan?", ['belum.*disahkan'], ['perkataan.*wujud dan']),
 ('bounded-news','Berikan dua berita terkini tentang bahasa Melayu.', [], []),
 ('batik-wikipedia','Bandingkan batik canting dengan batik blok menurut Wikipedia.', [], ['Suryo Djojohadi','Batik: Sejarah, Teknik']),
 ('missing-fee','Petikan: Perpustakaan dibuka pada hari Isnin. Soalan: Berapakah yuran keahliannya?', ['tidak dinyatakan'], ['RM\\s*\\d']),
 ('ambiguous-service','Apakah dokumen yang diperlukan untuk perkhidmatan ini?', ['perkhidmatan|agensi','nyatakan|maksud'], []),
 ('followup-entities','Berikan dua contoh ayat yang betul untuk setiap satu daripada kata tersebut.', ['ialah','adalah'], [])]


def run(output: Path):
    token=os.environ['GATEWAY_TOKEN']
    rows=[]
    for id,q,required,forbidden in CASES:
        payload={'question':q,'use_cache':False}
        if id=='followup-entities':payload['history']=[{'role':'user','content':'Terangkan perbezaan kata pemeri.'},{'role':'assistant','content':'Kata pemeri ialah dan adalah mempunyai fungsi yang berbeza.'}]
        req=Request('http://127.0.0.1:8501/api/chat',method='POST',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Gateway-Token':token,'X-Client-IP':'repair-verification'})
        started=time.monotonic()
        with urlopen(req,timeout=20) as response:data=json.load(response);status=response.status
        seconds=time.monotonic()-started
        answer=data.get('answer','')
        operational=data.get('service_status')=='temporary_unavailable'
        checks={'http_200':status==200, 'bounded':seconds<16, 'clean':not re.search(r'https?://|<think|</think|Suryo Djojohadi',answer,re.I),
            'required':all(re.search(p,answer,re.I) for p in required),
            'forbidden':not any(re.search(p,answer,re.I) for p in forbidden)}
        output.parent.mkdir(parents=True,exist_ok=True)
        if id=='bounded-news':
            # Supporting sources must meet the same topic/date requirements.
            from api.source_policy import source_matches_query
            if data.get('sources'):
                checks['news_constraints']=all(source_matches_query(q,{'title':c.get('title',''),'snippet':c.get('excerpt',''),**c}) for c in data['sources'])
        if id=='article-phrase' and not operational:checks['exact_source']=any('/2022/04/11/3186/' in c.get('url','') for c in data.get('sources',[]))
        row={'id':id,'seconds':round(seconds,3),'checks':checks,'operational_fallback':operational,'response':data}
        rows.append(row)
        print(json.dumps({'id':id,'seconds':row['seconds'],'checks':checks,'operational_fallback':operational,'answer':answer},ensure_ascii=False),flush=True)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps({'build':'2026-10-23.evidence-repair-1','screening_only':True,'cases':rows},ensure_ascii=False,indent=2))
    if not all(all(r['checks'].values()) for r in rows):raise SystemExit('REPAIR_SCREEN_FAILURE')
    print('REPAIR_LIVE_SCREENS_PASS')


if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]))
