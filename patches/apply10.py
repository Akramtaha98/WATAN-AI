P='/home/akram/watan-gpu0/patch/'
F='/home/akram/watan-gpu0/app/api/output_policy.py'
s=open(F).read()
rd=lambda n: open(P+n).read().rstrip('\n')
a1='@lru_cache(maxsize=2048)\ndef is_malay'
a2=rd('a2_old.txt')
a3=rd('a3_old.txt')
for a in (a1,a2,a3): assert s.count(a)==1,('anchor',a[:50],s.count(a))
s=s.replace(a1,rd('op_defs.py')+'\n'+a1).replace(a2,rd('a2_new.txt')).replace(a3,rd('a3_new.txt'))
open(F,'w').write(s)
print('PATCHED10')
