p='/home/akram/watan-gpu0/app/api/main.py'
L=open(p).read().split('\n')
old=r'\w*tulis\w*|eja\w*|'
new=r'\w*tulis\w*|menulis|penulisan|mengeja|dieja|ejaan|\beja\b|'
n=0
for i,l in enumerate(L):
    if 'ke ?mana' in l and old in l and '_re_c.compile' in l:
        L[i]=l.replace(old,new); n+=1
assert n==1,n
open(p,'w').write('\n'.join(L))
print('PATCHED4')
