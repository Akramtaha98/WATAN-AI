import json,time,urllib.request,sys,re
TOK=open('/home/akram/watan-gpu0/gateway_token').read().strip()
Q=[('G1','apa makanan tengahari yang sedap?'),('G2','bagaimana cuaca hari ini?'),('G3','cadangkan hadiah hari jadi untuk ibu'),('G4','Ke mana perginya Ali semalam?'),('G5','apa tip untuk tidur lebih awal?'),('G6','Apakah buah-buahan yang baik untuk kesihatan?'),('G7','Apakah perbezaan antara kereta api dan tren?'),
('P1','Berdasarkan petikan ini: "Ali pergi ke pasar pada hari Isnin dan membeli tiga biji epal." Berapa biji epal yang dibeli Ali?'),('P2','Baca teks ini: "Hujan turun lebat di Kuala Lumpur semalam sehingga menyebabkan banjir kilat." Apakah akibat hujan lebat itu?')]
o=[]
for i,(k,q) in enumerate(Q):
    r=urllib.request.Request('http://127.0.0.1:8502/api/chat',data=json.dumps({'question':q}).encode(),headers={'content-type':'application/json','x-gateway-token':TOK,'X-Client-IP':'10.7.2.%d'%i},method='POST')
    t=time.time()
    try: j=json.load(urllib.request.urlopen(r,timeout=90))
    except Exception as e: j={'answer':str(e)}
    a=' '.join((j.get('answer') or '').split())
    leak=bool(re.search(r'petikan|perenggan|teks yang diberikan|dinyatakan oleh',a,re.I))
    o.append('%s | %ss | %s | %s | PETIKAN_MENTION=%s\n  Q: %s\n  A: %s\n'%(k,round(time.time()-t,1),j.get('model_used'),j.get('retrieval_source'),leak,q,a[:380]))
open(sys.argv[1],'w').write('\n'.join(o))
print('ROUTE-DONE')
