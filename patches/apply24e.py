M='/home/akram/watan-gpu0/app/api/main.py'
m=open(M).read()
c='if re.search(r"\\b(?:keputusan|skor|markah)\\b'
assert m.count(c)==1,'rt'
i=m.index(c); ls=m.rfind('\n',0,i)+1; ind=m[ls:i]
blk=ind+'if re.search(r"\\b(?:siapa(?:kah)?|who)\\b.{0,40}\\b(?:perdana\\s+menteri|menteri\\s+besar|presiden|prime\\s+minister)\\b.{0,40}\\b(?:hari\\s+ini|sekarang|kini|semasa|terkini|today|now|current)\\b", req.question or "", re.I | re.S):\n'+ind+'    return ChatResponse(answer="Maaf, saya tidak dapat mengesahkan jawatan atau peristiwa semasa secara langsung. Sila semak sumber rasmi kerajaan untuk maklumat terkini.", intent="unsupported", model_used="rule-based", retrieval_source="none", insufficient_context=True, response_time_ms=0)\n'
m=m[:ls]+blk+m[ls:]
open(M,'w').write(m)
print('APPLIED24E')
