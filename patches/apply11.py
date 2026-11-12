W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/'
m=open(A+'main.py').read()
a1='def create_app(settings: Optional[Settings] = None'
a2='            return ChatResponse(answer=CRISIS_ANSWER, intent="SAFETY_CRISIS", model_used="none", retrieval_source="safety_guard", response_time_ms=0)\n'
for a in (a1,a2): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'ctx_defs.py').read()+'\n'+a1)
m=m.replace(a2,a2+open(P+'ctx_guard.py').read())
open(A+'main.py','w').write(m)
print('PATCHED11')
