import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
Q=[('P1','Kenal pasti kesalahan bahasa dalam ayat ini: "Setiap murid-murid mesti hadir ke sekolah pada pukul 7.30 pagi."'),
('P2','Betulkan petikan berikut: "Semua pelajar-pelajar diwajibkan memakai pakaian seragam. Mereka mengulangkaji pelajaran di perpustakaan. Tujuan perhimpunan ini adalah menyampaikan maklumat."'),
('P3','Nyatakan kesalahan bahasa dalam petikan ini: "Guru-guru itu telah memberi ucapan. Setiap pelajar-pelajar dikehendaki hadir. Matlamat program ini ialah untuk meningkatkan kemahiran."'),
('P4','Apakah kesalahan bahasa dalam ayat ini: "Murid-murid itu belajar dengan rajin."')]
o=[]
for i,(k,q) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.3.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s\n  Q: %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),q,' '.join((j.get('answer') or '').split())))
open(sys.argv[1],'w').write('\n'.join(o))
print('PASSAGE-DONE')
