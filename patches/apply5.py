W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/'
m=open(A+'main.py').read()
a1='def create_app(settings: Optional[Settings] = None'
a2='                return ChatResponse(answer=_ans, intent="CURATED_RULE", model_used="curated-rules", retrieval_source="reviewed_dbp_rules", response_time_ms=0)\n'
a3='def is_followup(q: str, history: list[dict]) -> bool:\n    return requires_context(q)\n'
for a in (a1,a2,a3): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'pemeri_defs.py').read()+'\n'+a1)
m=m.replace(a2,a2+open(P+'pemeri_guard.py').read())
m=m.replace(a3,'def is_followup(q: str, history: list[dict]) -> bool:\n    return requires_context(q) and not _is_complete_query(q)\n')
open(A+'main.py','w').write(m)
print('PATCHED5')
