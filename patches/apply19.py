W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/main.py'
m=open(A).read()
a1='def create_app(settings: Optional[Settings] = None'
a2='            return ChatResponse(answer=_mo, intent="CURATED_RULE", model_used="curated-rules", retrieval_source="reviewed_dbp_rules", response_time_ms=0)\n'
for a in (a1,a2): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'defs19.py').read().rstrip('\n')+'\n'+a1)
m=m.replace(a2,a2+open(P+'guard19.txt').read())
open(A,'w').write(m)
print('PATCHED19')
