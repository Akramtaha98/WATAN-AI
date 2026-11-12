W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/'
s=open(A+'main.py').read()
a1='def create_app(settings: Optional[Settings] = None'
a2='    async def process_chat(req: ChatRequest):\n        started = time.perf_counter()\n'
a3='# Repair pass: only used when the lint finds informal Malay'
for a in (a1,a2,a3): assert s.count(a)==1,('anchor',a[:40],s.count(a))
s=s.replace(a1,open(P+'crisis_defs.py').read()+'\n'+a1)
s=s.replace(a2,a2+open(P+'crisis_guard.py').read())
s=s.replace(a3,open(P+'rules_apply.py').read()+'\n'+a3)
open(A+'main.py','w').write(s)
t=open(A+'system_prompts.py').read()
open(A+'system_prompts.py','w').write(t+'\n'+open(P+'rules_def.py').read())
print('PATCHED')
