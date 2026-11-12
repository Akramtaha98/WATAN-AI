W='/home/akram/watan-gpu0/'
A=W+'app/api/main.py'
m=open(A).read()
a1='def create_app(settings: Optional[Settings] = None'
assert m.count(a1)==1
m=m.replace(a1,open(W+'patch/defs17.py').read().rstrip('\n')+'\n'+a1)
open(A,'w').write(m)
print('PATCHED17')
