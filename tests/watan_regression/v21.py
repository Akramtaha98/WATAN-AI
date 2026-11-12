import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
D=chr(34)
S1='(i) Pelajar itu menselesaikan tugasan dengan baik. (ii) Calon telah ditemuduga oleh panel pada tahun 90 an. (iii) Kami bertemu di rumah.'
Q=[('e1 both','Dalam petikan di bawah, senaraikan kesalahan imbuhan dan ejaan: '+S1),
('e2 imbuhan only','Kenal pasti kesalahan imbuhan dalam petikan di bawah: '+S1),
('e3 ejaan only','Kenal pasti kesalahan ejaan dalam petikan di bawah: '+S1),
('p1 perintah list','Kenal pasti jenis ayat perintah: (i) Kamu perlu dapatkan kebenaran dahulu. (ii) Tolong jelaskan perkara itu. (iii) Sudilah datang ke majlis kami. (iv) Janganlah sesekali berputus asa. (v) Usahlah dikenang kisah lama.'),
('p2 single','Apakah jenis ayat perintah ini: '+D+'Sila duduk.'+D),
('p3 single suruhan','Apakah jenis ayat: '+D+'Kamu buat dulu kerja ini.'+D),
('p4 di bawah','Dalam petikan di bawah, kenal pasti jenis ayat perintah: (i) Minta tunggu sebentar. (ii) Jemput makan. (iii) Jangan lari.'),
('r1 di vs ke still','apa beza di dan ke?'),
('r2 pemeri numbered','Nilai ayat ini: (1) Ali ialah seorang guru. (2) Dia adalah rajin. (3) Dia adalah pergi ke pasar.')]
o=[]
for i,(k,q) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.21.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),' '.join((j.get('answer') or '').split())[:650]))
open(sys.argv[1],'w').write('\n'.join(o))
print('V21-DONE')
