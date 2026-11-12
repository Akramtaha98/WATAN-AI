W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/main.py'
m=open(A).read()
a1='def create_app(settings: Optional[Settings] = None'
qm='        _qm = _QUOT_RE.search(req.question or "")\n'
dc='        if _qm and _DISAMB_RE.search(req.question or ""):\n'
dq='{"role": "user", "content": "Ayat: " + _qm.group(1)}'
g21=open(P+'guard21.txt').read()
for a in (a1,qm,dc,dq,g21): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'defs23.py').read().rstrip('\n')+'\n'+a1)
m=m.replace(qm,open(P+'catat23.txt').read()+qm)
m=m.replace(dc,open(P+'dis23.txt').read()+'        if _dsrc and (_DISAMB_RE.search(_dq) or _TWO_RE.search(_dq)):\n')
m=m.replace(dq,'{"role": "user", "content": "Ayat: " + _dsrc}')
m=m.replace(g21,g21+open(P+'errbr23.txt').read())
open(A,'w').write(m)
print('PATCHED23')
