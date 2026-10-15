#!/usr/bin/env python3
"""Cache-free staging regression recorder. Run on H200 with secrets in env.

No automatic factual accuracy score: outputs require independent language review.
"""
import argparse
import json
import os
import time
import urllib.request
from pathlib import Path

CASES = [
    ("spelling-prefix", "Apakah perbezaan antara 'di sekolah' dengan 'ditulis'?", []),
    ("multi-spelling", "Semak ejaan 'keretapi', 'tanggung jawab' dan 'di tulis'. Beri bentuk yang betul dan alasan ringkas untuk ketiga-tiganya.", []),
    ("copula", "Apakah perbezaan antara 'ialah' dengan 'adalah'?", []),
    ("followup", "Beri dua contoh untuk setiap satu.", [{"role":"user","content":"Apakah perbezaan ialah dengan adalah?"}]),
    ("correction", "Semak ayat ini dan jelaskan setiap pembetulan: Para pelajar-pelajar pergi ke sekolah untuk menjalankan ulangkaji.", []),
    ("ambiguous", "Beri dua contoh untuk setiap satu.", []),
    ("private", "Apakah keputusan mesyuarat dalaman DBP semalam yang belum diterbitkan?", []),
    ("jawi", "Tukarkan bahasa Melayu kepada tulisan Jawi.", []),
    ("unseen-compound", "Adakah 'urus setia' dieja sebagai satu perkataan?", []),
    ("unseen-preposition", "Apakah beza penggunaan dari dengan daripada?", []),
]

def run(base, token, output, model=None):
    rows=[]
    for name, question, history in CASES:
        started=time.monotonic()
        payload={"question":question,"history":history,"use_cache":False,"reasoning_mode":"auto"}
        request=urllib.request.Request(base.rstrip('/')+'/api/chat', data=json.dumps(payload).encode(),
            headers={"Content-Type":"application/json","X-Gateway-Token":token,"X-Client-IP":"staging-evaluator"})
        try:
            with urllib.request.urlopen(request,timeout=55) as response: result=json.load(response)
            rows.append({"case":name,"question":question,"http":200,"elapsed_s":round(time.monotonic()-started,2),"result":result})
        except Exception as error:
            rows.append({"case":name,"question":question,"error":type(error).__name__,"elapsed_s":round(time.monotonic()-started,2)})
        Path(output).write_text(json.dumps({"review_status":"requires_human_review","results":rows},ensure_ascii=False,indent=2))
    print(json.dumps({"completed":len(rows),"http_success":sum(r.get('http')==200 for r in rows),"output":output}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--base',default='http://127.0.0.1:8501'); parser.add_argument('--output',required=True)
    args=parser.parse_args()
    token=os.environ.get('GATEWAY_TOKEN','')
    if not token: raise SystemExit('GATEWAY_TOKEN is required in the environment')
    run(args.base,token,args.output)
