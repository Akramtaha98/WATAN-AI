import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
AR=''.join(chr(int(h,16)) for h in '0645 0627 0020 0645 0639 0646 0649 0020 0643 0644 0645 0629 0020 0643 062a 0627 0628 061f'.split())
Q=[('A1 MS','apa maksud peribahasa bagai aur dengan tebing?'),('A2 MS','siapa pengarang novel Salina?'),('A3 MS','kenapa kita kena guna bahasa baku?'),('A4 MS','bila Hari Kebangsaan disambut?'),('A5 MS','Apa maksud peribahasa "alah membeli menang memakan"?'),('A6 MS','apa beza di dan ke?'),('A7 MS quote','Terangkan ungkapan dalam petikan ini: "Hati kuman sama dicecah, hati gajah sama dilapah."'),('A8 MS','pasal apa kita guna ejaan baru'),
('B1 EN','What is the meaning of the proverb: a stitch in time saves nine?'),('B2 EN','Who wrote the novel Salina and when was it published?'),('B3 AR',AR),('B4 EN','Please correct this sentence: He go to school every day.')]
o=[]
for i,(k,q) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.1.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    a=' '.join((j.get('answer') or '').split())
    o.append('%s | %ss | %s | %s | REFUSED=%s\n  Q: %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),'hanya beroperasi dalam Bahasa Melayu' in a,q.encode('unicode_escape').decode()[:90],a[:300]))
open(sys.argv[1],'w').write('\n'.join(o))
print('LANG-DONE')
