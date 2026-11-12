W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/'
m=open(A+'main.py').read()
a1='def create_app(settings: Optional[Settings] = None'
a2=open(P+'passage_guard.py').read()
a3='return result.model_copy(update={"answer":present_answer(result.answer, supplied_text=result.retrieval_source == "user_passage")})'
for a in (a1,a2,a3): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'rt_defs.py').read()+'\n'+a1)
m=m.replace(a2,a2+open(P+'rt_guard.py').read())
m=m.replace(a3,open(P+'rt_ret.py').read().rstrip('\n'))
open(A+'main.py','w').write(m)
print('PATCHED14')
