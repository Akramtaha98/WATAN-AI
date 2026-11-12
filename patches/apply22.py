W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/main.py'
m=open(A).read()
a1='def create_app(settings: Optional[Settings] = None'
e1='    return imb, eja\n'
q1='len(req.context) >= 25 and _PQA_CUE.search(q)))'
q2='Maklumat tersebut tidak dinyatakan dalam petikan yang diberikan. JANGAN guna'
for a in (a1,e1,q1,q2): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'defs22.py').read().rstrip('\n')+'\n'+a1)
m=m.replace(e1,open(P+'err22.txt').read())
m=m.replace(q1,'len(req.context) >= 25 and _PQA_CUE.search(q)) or (_PQA_CUE2.search(q) and _re_c.search(r"\\b\\d+\\.\\s", q)))')
m=m.replace(q2,'Maklumat tersebut tidak dinyatakan dalam petikan yang diberikan. Jika terdapat beberapa soalan bernombor (1., 2., (i), (ii)), jawab SETIAP soalan mengikut nombor yang sama dalam format bernombor; jangan langkau mana-mana soalan, dan untuk setiap soalan yang jawapannya tiada dalam teks tulis tepat: Maklumat tersebut tidak dinyatakan dalam petikan yang diberikan. JANGAN guna')
open(A,'w').write(m)
print('PATCHED22')
