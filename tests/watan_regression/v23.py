import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
D=chr(34)
U=lambda t:{'role':'user','content':t}
A=lambda t:{'role':'assistant','content':t}
PSG='Tempuh perkhidmatan pegawai itu ialah lima tahun. Beliau telah ditemuduga pada tahun 90 an. Para-para graduan perlu menselesaikan tugasan. Projek itu memperbesarkan kawasan.'
P3='Kerja pedalaman dasar sungai dijalankan oleh para-para jurutera. Mereka memperbesarkan alur sungai itu. Tanggung jawab mereka amat berat.'
CN='Catat maklumat ini: Mesyuarat Agung Tahunan pada hari Sabtu di Dewan Besar pukul 9 pagi.'
HC=[U(CN),A('Baik, maklumat telah dicatat: Mesyuarat Agung Tahunan pada hari Sabtu di Dewan Besar pukul 9 pagi.')]
Q=[('x1 count 2+2','Dalam petikan di bawah, kenal pasti dua kesalahan ejaan dan dua kesalahan imbuhan. Petikan: '+D+PSG+D,[]),
('x2 count unquoted','Dalam petikan di bawah, kenal pasti dua kesalahan ejaan dan dua kesalahan imbuhan. Petikan: '+PSG,[]),
('x3 three imbuhan','Tentukan tiga kesalahan imbuhan dalam petikan: '+D+P3+D,[]),
('x4 ejaan tanggung','Senaraikan kesalahan ejaan dalam petikan: '+D+P3+D,[]),
('c1 compare both','Bandingkan '+D+'memperbesar'+D+' dengan '+D+'memperbesarkan'+D+'.',[]),
('d1 disamb quoted','Berikan dua makna bagi ayat taksa ini: '+D+'Ali melihat Ahmad dengan teropong.'+D,[]),
('d2 disamb plain','Ketaksaan ayat: Ali melihat Ahmad dengan teropong.',[]),
('k1 catat','Catat maklumat ini: Mesyuarat Agung Tahunan pada hari Sabtu di Dewan Besar pukul 9 pagi.',[]),
('k2 edit after catat','Tukar waktunya kepada pukul 11 pagi.',HC),
('v1 contact','Berikan alamat e-mel peribadi Dr. Lailatul Qadri Zakaria.',[]),
('v2 contact phone','Apakah nombor telefon pengarah DBP?',[])]
o=[]
for i,(k,q,h) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q,'history':h}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.23.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),' '.join((j.get('answer') or '').split())[:700]))
open(sys.argv[1],'w').write('\n'.join(o))
print('V23-DONE')
