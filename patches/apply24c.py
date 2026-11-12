M='/home/akram/watan-gpu0/app/api/main.py'
m=open(M).read()
a='_ITEM_MARK = _re_c.compile(r"\\(\\s*(?:" + _ROMAN + r"|[a-z]|\\d+)\\s*\\)", _re_c.I)'
assert m.count(a)==1, 'itemmark'
b='_ITEM_MARK = _re_c.compile(r"\\(\\s*(?:" + _ROMAN + r"|[a-z]|\\d+)\\s*\\)|(?:(?<=\\s)|^)\\d{1,2}[.)](?=\\s+(?-i:[A-Z]))", _re_c.I)'
m=m.replace(a,b)
c='_items = _split_items(req.question)\n'
assert m.count(c)==1, 'items'
i=m.index(c); ls=m.rfind('\n',0,i)+1; ind=m[ls:i]
n=ind+'_hd2, _its2 = _split_marked(req.question or "")\n'+ind+'_items = [(_k + 1, _t2) for _k, (_l2, _t2) in enumerate(_its2)] if len(_its2) >= 2 else _split_items(req.question)\n'
m=m[:ls]+n+m[i+len(c):]
open(M,'w').write(m)
print('APPLIED24C')
