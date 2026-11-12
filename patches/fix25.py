p='/home/akram/watan-gpu0/build25.py'
s=open(p).read()
a="    tree=ast.parse(open('%s/%s.py'%(W,t)).read())\n"
assert s.count(a)==1
b=a+"    env={}\n    def ev(x):\n        if isinstance(x,ast.Constant): return x.value if isinstance(x.value,str) else None\n        if isinstance(x,ast.Name): return env.get(x.id)\n        if isinstance(x,ast.BinOp) and isinstance(x.op,ast.Add):\n            l,r_=ev(x.left),ev(x.right)\n            return l+r_ if isinstance(l,str) and isinstance(r_,str) else None\n        return None\n    for st_ in tree.body:\n        if isinstance(st_,ast.Assign) and len(st_.targets)==1 and isinstance(st_.targets[0],ast.Name):\n            val=ev(st_.value)\n            if isinstance(val,str): env[st_.targets[0].id]=val\n"
s=s.replace(a,b)
c="if isinstance(n,(ast.Tuple,ast.List)) and len(n.elts)>=2 and all(isinstance(e,ast.Constant) and isinstance(e.value,str) for e in n.elts[:2]):"
assert s.count(c)==1
s=s.replace(c,"if isinstance(n,(ast.Tuple,ast.List)) and len(n.elts)>=2 and all(isinstance(ev(e),str) for e in n.elts[:2]):")
d="v=[e.value if isinstance(e,ast.Constant) else None for e in n.elts]"
assert s.count(d)==1
s=s.replace(d,"v=[ev(e) for e in n.elts]")
open(p,'w').write(s); print('FIX25-OK')
