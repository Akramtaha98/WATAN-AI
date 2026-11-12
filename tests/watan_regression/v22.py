import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
PS='Mesyuarat jawatankuasa diadakan pada hari Isnin di Dewan Seri Utama pada pukul 9 pagi dan dihadiri oleh dua puluh ahli.'
QQ='1. Bilakah mesyuarat diadakan? 2. Di manakah mesyuarat diadakan? 3. Siapakah pengerusi mesyuarat? 4. Berapakah ahli yang hadir?'
S2='(i) Tempuh perkhidmatannya ialah dua tahun. (ii) Mereka kerja sama dengan syarikat itu. (iii) Syarikat itu memperbesarkan kilangnya. (iv) Pegawai itu menselesaikan masalah.'
Q=[('m1 multi-q label','Petikan: '+PS+' Berdasarkan petikan di atas sahaja, jawab: '+QQ),
('m2 multi-q di bawah','Dalam petikan di bawah, jawab semua soalan berdasarkan petikan sahaja. '+PS+' '+QQ),
('m3 multi-q 2','Berdasarkan petikan di bawah sahaja, jawab soalan 1 dan 2. '+PS+' 1. Bilakah mesyuarat diadakan? 2. Siapakah setiausaha mesyuarat?'),
('e1 four errors','Senaraikan kesalahan ejaan dan imbuhan dalam petikan di bawah: '+S2),
('pm negation','Nilai ayat ini: (1) Pelaksanaan itu adalah tidak mencukupi. (2) Hasilnya ialah tidak memuaskan. (3) Sumber itu adalah tidak jelas.'),
('rt1 news','Apakah berita terkini hari ini?'),
('rt2 score','Berapakah skor perlawanan bola semalam?'),
('rt3 PM','Siapakah Perdana Menteri Malaysia pada hari ini?'),
('c1 perintah','Kenal pasti jenis ayat perintah: (i) Sila kemukakan dokumen itu. (ii) Janganlah mengabaikan peraturan. (iii) Mohon bantuan anda.')]
o=[]
for i,(k,q) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.22.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),' '.join((j.get('answer') or '').split())[:700]))
open(sys.argv[1],'w').write('\n'.join(o))
print('V22-DONE')
