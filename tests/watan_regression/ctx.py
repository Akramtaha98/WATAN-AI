import json,time,urllib.request,sys
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
U=lambda t:{'role':'user','content':t}
A=lambda t:{'role':'assistant','content':t}
H1=[U('Saya nak tanya tentang ayat ini: Dia adalah pergi ke pasar setiap hari.'),A('Baik, sila nyatakan apa yang ingin anda ketahui tentang ayat itu.')]
H2=[U('Apakah maksud peribahasa bagai aur dengan tebing?'),A('Bagai aur dengan tebing menggambarkan hubungan erat dan sikap saling menolong.')]
H3=[U('Adakah tanggungjawab ditulis satu perkataan atau dua?'),A('Tanggungjawab ditulis sebagai satu perkataan kerana ia kata majmuk mantap.')]
H5=[U('Siapa pengarang novel Salina?'),A('Pengarang novel Salina ialah Datuk A. Samad Said.')]
Q=[('S1 betulkan ayat tadi','Betulkan ayat tadi.',H1),('S2 contoh','Beri contoh ayat.',H2),('S3 mengapa','Mengapa?',H3),('S4 topic switch','Apakah fungsi tanda soal?',H2),('S5 pronoun','Bila dia dilahirkan?',H5),('S6 no history','Apa maksudnya?',[]),('S7 maksud','Apa maksudnya?',H2),('S8 lagi','Contoh lagi.',H3)]
o=[]
for i,(k,q,h) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q,'history':h}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.9.1.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    o.append('%s | %ss | %s | %s | %s\n  Q: %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('intent'),j.get('model_used'),j.get('retrieval_source'),q,' '.join((j.get('answer') or '').split())[:420]))
open(sys.argv[1],'w').write('\n'.join(o))
print('CTX-DONE')
