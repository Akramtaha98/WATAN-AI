import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
D=chr(34)
Q=[('t1 pasif list','Tukarkan ayat berikut kepada ayat pasif: 1. Saya sudah menghantar borang permohonan itu semalam. 2. Kamu mesti menyiapkan tugasan tersebut. 3. Pihak polis telah menahan suspek itu. 4. Kami akan menyerahkan laporan itu kepada pihak pengurusan.'),
('t2 kata sendi list','Betulkan kata sendi nama dalam ayat berikut: 1. Buku itu ada dengan Cikgu Ahmad. 2. Mesyuarat akan diadakan di hari Jumaat. 3. Borang permohonan itu diserahkan ke pihak pengurusan. 4. Dia pergi ke pasar.'),
('t3 ejaan six','Betulkan ejaan dalam ayat berikut: 1. Mereka bekerja sama dalam projek itu. 2. Tanggung jawab pengerusi amat berat. 3. Gambarajah itu jelas. 4. Urusetia mesyuarat sudah bersedia. 5. Aturcara majlis dihantar semalam. 6. Pelajar antarabangsa dan bumiputera hadir.'),
('t4 pemeri list','Nilai penggunaan ialah dan adalah: (i) Keputusan itu adalah tidak munasabah. (ii) Hasilnya ialah tidak memuaskan. (iii) Punca utama pencemaran sungai itu ialah pembuangan sisa toksik. (iv) Matlamat utama adalah untuk meningkatkan kualiti. (v) Dia adalah tidak pergi.'),
('t5 tempuh','Kenal pasti kesalahan ejaan: (i) Tempuh pembelajaran ialah empat tahun. (ii) Dia menempuh banyak cabaran. (iii) Tempuh kontrak itu tamat.'),
('t6a pasif single','Tukarkan ayat ini kepada ayat pasif: Pihak pengurusan telah meluluskan borang permohonan itu.'),
('t6b aktif single','Apakah ayat aktif bagi: '+D+'Borang permohonan itu telah dihantar oleh pihak pengurusan.'+D),
('t7 sports','Apakah keputusan perlawanan Harimau Malaya malam tadi?'),
('t8 mensasarkan','Kenal pasti kesalahan imbuhan: (i) Kempen itu mensasarkan golongan muda. (ii) Mereka menselesaikan masalah itu.')]
o=[]
for i,(k,q) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.24.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),' '.join((j.get('answer') or '').split())[:800]))
open(sys.argv[1],'w').write('\n'.join(o))
print('V24-DONE')
