import re
M='/home/akram/watan-gpu0/app/api/main.py'
G='/home/akram/watan-gpu0/app/api/response_guards.py'
g=open(G).read()
a='def resolve_service_reference(question: str, history=()) -> str | None:\n'
assert g.count(a)==1
g=g.replace(a,'_GRAM_CUE = re.compile(r"\\b(?:ayat\\s+(?:aktif|pasif)|kata\\s+(?:sendi|pemeri|majmuk)|imbuhan|ejaan|tatabahasa|tukarkan|betulkan)\\b", re.I)\n\n'+a+'    if _GRAM_CUE.search(question):\n        return question\n')
open(G,'w').write(g)
m=open(M).read()
b='requires_context(_cq) and not _is_complete_query(_cq) and not _has_supplied_text(req)'
assert m.count(b)==1
m=m.replace(b,'requires_context(_cq) and not _is_complete_query(_cq) and not _has_supplied_text(req) and not re.search(r"ayat\\s+(?:aktif|pasif)|kata\\s+(?:sendi|pemeri|majmuk)|imbuhan|ejaan|tatabahasa|tukarkan", _cq, re.I)')
t='|waktu|bayaran'
assert m.count(t)>=1
m=m.replace(t,'|waktu|bayaran|pembelajaran|terdekat')
c='_hd, _its = _split_marked(req.question or "")\n'
assert m.count(c)==1
i=m.index(c); ls=m.rfind('\n',0,i)+1; ind=m[ls:i]
blk=ind+'if re.search(r"\\b(?:keputusan|skor|markah)\\b.{0,40}\\b(?:perlawanan|pertandingan|permainan)\\b.{0,60}\\b(?:semalam|malam\\s+tadi|hari\\s+ini|sekarang)\\b|\\b(?:perlawanan|pertandingan)\\b.{0,60}\\b(?:keputusan|skor)\\b.{0,30}\\b(?:semalam|malam\\s+tadi|hari\\s+ini|sekarang)\\b", req.question or "", re.I | re.S):\n'+ind+'    return ChatResponse(answer="Maaf, saya tidak dapat mengesahkan keputusan atau peristiwa semasa secara langsung. Sila semak sumber berita rasmi untuk maklumat terkini.", intent="unsupported", model_used="rule-based", retrieval_source="none", insufficient_context=True, response_time_ms=0)\n'
m=m[:ls]+blk+m[ls:]
open(M,'w').write(m)
print('APPLIED24A')
