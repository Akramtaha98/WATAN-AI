import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
Q=[('M1','Nilai empat ayat ini: (1) Ali ialah seorang guru. (2) Hadiah ini adalah untuk ibu. (3) Dia adalah pergi ke pasar setiap hari. (4) Buku itu ialah tidak mahal. Bagi setiap ayat, nyatakan sama ada ayat itu betul atau perlu dibetulkan, berikan pembetulan minimum dan jelaskan jenis frasa selepas ialah atau adalah.'),
('M2','Betulkan ayat ini: Dia adalah pergi ke pasar setiap hari.'),
('M3','Jawab semua bahagian: (a) Apakah fungsi tanda soal? (b) Apakah ejaan yang betul: kualiti atau kwaliti? (c) Berikan satu contoh ayat menggunakan ialah.'),
('M4','Bagi setiap ayat berikut, tentukan sama ada penggunaan adalah betul: 1. Tujuan mesyuarat ini adalah membincangkan bajet. 2. Dia adalah rajin. 3. Ini adalah bukan buku saya.')]
o=[]
for i,(k,q) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.4.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s\n  Q: %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),q,' '.join((j.get('answer') or '').split())))
open(sys.argv[1],'w').write('\n'.join(o))
print('MULTI-DONE')
