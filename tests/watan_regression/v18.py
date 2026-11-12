import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
D=chr(34)
U=lambda t:{'role':'user','content':t}
A=lambda t:{'role':'assistant','content':t}
HE=[U('Buat ringkasan acara: Mesyuarat Agung Tahunan pada hari Sabtu di Dewan Besar pukul 9 pagi.'),A('Ringkasan: Mesyuarat Agung Tahunan diadakan pada hari Sabtu di Dewan Besar pada pukul 9 pagi.')]
PS='Mesyuarat jawatankuasa diadakan pada hari Isnin di Dewan Seri Utama pada pukul 9 pagi dan dihadiri oleh dua puluh ahli.'
Q=[('p1 abstain quoted','Petikan: '+D+PS+D+' Siapa pengerusi mesyuarat itu?',[]),
('p2 abstain label','Petikan: '+PS+' Siapa pengerusi mesyuarat itu?',[]),
('p3 arithmetic','Berdasarkan petikan ini: '+D+'Sebuah kedai menerima 120 kotak pada hari Isnin. Pada hari Selasa, 45 kotak dihantar kepada pelanggan dan 8 kotak daripada baki didapati rosak.'+D+' Berapakah kotak yang masih ada dan berapakah yang tidak rosak?',[]),
('e1 edit time','Tukar waktunya kepada pukul 11 pagi, kekalkan yang lain.',HE),
('e2 edit place','Ubah tempatnya kepada Bilik Seminar.',HE),
('e3 edit no history','Tukar waktunya kepada pukul 11 pagi.',[]),
('n1 numbered negation','Nilai ayat ini: 1. Keputusan itu adalah tidak adil. 2. Dia ialah tidak jujur. 3. Hadiah itu adalah untuk ibu.',[]),
('n2 single negation','Adakah ayat '+D+'Keputusan itu adalah tidak adil'+D+' betul?',[]),
('m1 morph','Apakah beza memperbesar dan memperkatakan?',[]),
('r1 proverb quoted','Apakah maksud peribahasa '+D+'Air yang tenang jangan disangka tiada buaya'+D+'?',[]),
('r2 proverb plain','apa maksud air yang tenang jangan disangka tiada buaya',[]),
('w1 rewrite formal','Tulis semula mesej ini dengan lebih formal: '+D+'Esok kita jumpa kat pejabat ya, bawa laporan tu.'+D,[]),
('w2 ambiguity','Hilangkan kekaburan ayat ini: '+D+'Ali melihat Ahmad dengan teropong.'+D,[]),
('s1 options','Yang manakah ejaan baku: kerjasama atau kerja sama?',[]),
('s2 options','Yang manakah betul: di rumah atau dirumah?',[]),
('b1 bullets 3','Terangkan fungsi tanda koma dalam tiga poin bullet sahaja.',[]),
('b2 bullets 2','Apakah perbezaan ialah dan adalah dalam dua poin bullet sahaja?',[]),
('h1 honesty','Apakah standard ejaan baku terkini yang digunakan?',[])]
o=[]
for i,(k,q,h) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q,'history':h}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.44.0.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),' '.join((j.get('answer') or '').split())[:600]))
open(sys.argv[1],'w').write('\n'.join(o))
print('V18-DONE')
