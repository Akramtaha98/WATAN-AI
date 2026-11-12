A='/home/akram/watan-gpu0/app/api/'
m=open(A+'main.py').read()
R=[('req = req.model_copy(update={"question": _rw})','req = req.model_copy(update={"question": _rw, "history": []})'),
('if _FU_SHORT.search(_cq.strip()):','if _FU_SHORT.search(_cq.strip()) or (requires_context(_cq) and not _is_complete_query(_cq)):'),
('return requires_context(q) and not _is_complete_query(q)','return bool(history) and requires_context(q) and not _is_complete_query(q)'),
('- Jangan jawab soalan. Jangan tambah fakta atau maklumat baharu.','- Jika pengguna meminta membetulkan, menyemak atau menilai ayat yang dibincangkan tadi, tulis soalan baharu dalam bentuk tepat: Betulkan ayat ini: (ayat itu).\n- Jangan jawab soalan. Jangan tambah fakta atau maklumat baharu.')]
for o,n in R:
    assert m.count(o)==1,('anchor',o[:40],m.count(o))
    m=m.replace(o,n)
open(A+'main.py','w').write(m)
print('PATCHED12')
