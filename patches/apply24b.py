P='/home/akram/watan-gpu0/patch/'
M='/home/akram/watan-gpu0/app/api/main.py'
m=open(M).read()
d='def create_app(settings: Optional[Settings] = None'
assert m.count(d)==1
m=m.replace(d,open(P+'defs24.py').read()+'\n'+d)
c='_hd, _its = _split_marked(req.question or "")\n'
assert m.count(c)==1
i=m.index(c); ls=m.rfind('\n',0,i)+1; ind=m[ls:i]
br=''.join(ind+x+'\n' for x in open(P+'br24.txt').read().splitlines())
j=i+len(c)
m=m[:j]+br+m[j:]
open(M,'w').write(m)
print('APPLIED24B')
