W='/home/akram/watan-gpu0/'
A=W+'app/api/'
g=open(A+'grounding.py').read()
anchor=r'(r"\b(tanggung ?jawab|kata majmuk mantap)\b"'
assert g.count(anchor)==1,g.count(anchor)
g=g.replace(anchor,open(W+'patch/rules_extra.txt').read()+anchor)
open(A+'grounding.py','w').write(g)
m=open(A+'main.py').read()
old=r'\b(?:eja\w*|dieja|terpisah|dirapatkan|rapat|jarak)\b'
new=r'\b(?:eja\w*|dieja|terpisah|dirapatkan|rapat|jarak|\w*tulis\w*|satu perkataan|dua perkataan|bercantum|dirangkaikan|ke ?mana|partikel|penegas|warisan|database|istilah|padanan)\b'
assert m.count(old)==1,m.count(old)
open(A+'main.py','w').write(m.replace(old,new))
print('PATCHED2')
