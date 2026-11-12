P='/home/akram/watan-gpu0/patch/'
M='/home/akram/watan-gpu0/app/api/main.py'
m=open(M).read()
d='def create_app(settings: Optional[Settings] = None'
assert m.count(d)==1
m=m.replace(d,open(P+'defs24d.py').read()+'\n'+d)
a="if a == 'tidak' and len(w) > 1 and (w[1] in _PEM_ADJ or (w[1] in _PEM_ADV and len(w) > 2 and w[2] in _PEM_ADJ)):"
assert m.count(a)==1,'pemkind'
b="if a == 'tidak' and len(w) > 1 and (w[1] in _PEM_ADJ or (w[1] in _PEM_ADV and len(w) > 2 and w[2] in _PEM_ADJ) or (len(w[1]) >= 4 and w[1] not in _PEM_VERB and w[1] not in _TIDAK_V and not _re_c.match(r'^(?:me|di)', w[1]))):"
m=m.replace(a,b)
c='async def _cv(t):\n'
assert m.count(c)==1,'cv'
i=m.index(c); ls=m.rfind('\n',0,i)+1; ind=m[ls:i]
ins=ind+'    _pr = None if _lab == "Ayat aktif" else _pasif_pron(t)\n'+ind+'    if _pr:\n'+ind+'        return _pr\n'
j=i+len(c)
m=m[:j]+ins+m[j:]
open(M,'w').write(m)
print('APPLIED24D')
