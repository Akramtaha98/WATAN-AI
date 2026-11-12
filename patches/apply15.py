p='/home/akram/watan-gpu0/app/api/main.py'
L=open(p).read().split('\n')
idx=[i for i,l in enumerate(L) if l.startswith('_PQA_QUOTE')]
print('found',idx)
assert len(idx)==1
L[idx[0]]='_PQA_QUOTE = _re_c.compile("[\\"" + chr(0x201c) + chr(0x2018) + "][^\\"" + chr(0x201d) + chr(0x2019) + "]{25,}[\\"" + chr(0x201d) + chr(0x2019) + "]")'
open(p,'w').write('\n'.join(L))
print('FIXED')
