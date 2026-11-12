W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/'
rd=lambda n: open(P+n).read().rstrip('\n')
m=open(A+'main.py').read()
a1='def create_app(settings: Optional[Settings] = None'
inj=open(P+'inj_guard.py').read()
ex='elif _EX_RE.search(_cq.strip()):'
clar='if _FU_SHORT.search(_cq.strip()) or (requires_context(_cq) and not _is_complete_query(_cq) and not _has_supplied_text(req)):'
g1='if _PQA_CUE.search(req.question or "") and _PQA_QUOTE.search(req.question or ""):'
g2='[{"role": "system", "content": PQA_SYSTEM}, {"role": "user", "content": req.question}]'
hs='return bool(req.context) or bool(_PQA_QUOTE.search(q))'
ic='return len(_ITEM_RE.findall(q)) >= 2 or len(q.split()) >= 18'
np1="    if a in _PEM_NEG:\n        return 'neg'\n"
np2="    if kind is None:\n        return None\n"
pe="- JANGAN tukar 'adalah' kepada 'ialah' apabila frasa selepasnya ialah frasa adjektif atau frasa sendi nama; ayat sebegitu sudah betul."
pa="Jangan sekali-kali menghasilkan pembetulan yang meletakkan ialah atau adalah terus sebelum kata kerja."
pq="Jika jawapan tiada dalam teks, jawab: Maklumat itu tidak dinyatakan dalam teks yang diberikan. Jawab ringkas dan langsung dalam Bahasa Melayu baku."
for a in (a1,inj,ex,clar,g1,g2,hs,ic,np1,np2,pe,pa,pq): assert m.count(a)==1,('anchor',a[:60],m.count(a))
m=m.replace(a1,rd('defs18.py')+'\n'+a1)
m=m.replace(inj,inj+open(P+'bul_guard.txt').read())
m=m.replace(ex,rd('edit_branch.txt').lstrip())
m=m.replace(clar,'if _FU_SHORT.search(_cq.strip()) or (requires_context(_cq) and not _is_complete_query(_cq) and not _has_supplied_text(req)) or (_EDIT_RE.search(_cq) and len(_cq.split()) <= 14):')
m=m.replace(g1,'if _is_pqa(req):')
m=m.replace(g2,'[{"role": "system", "content": PQA_SYSTEM}, {"role": "user", "content": ((("Teks: " + req.context + "\\n\\n") if req.context else "") + req.question)}]')
m=m.replace(hs,'return bool(req.context) or bool(_PQA_LABEL.search(q)) or bool(_PQA_QUOTE.search(q))')
m=m.replace(ic,ic+' or bool(_re_c.search(r":\\s*[^:]+\\batau\\b", q))')
m=m.replace(np1,open(P+'np1_new.txt').read())
m=m.replace(np2,open(P+'np2_new.txt').read())
m=m.replace(pe,pe+"\n- Pengecualian DBP: 'adalah tidak' + frasa adjektif (contoh: Keputusan itu adalah tidak adil) dibenarkan; jangan tandakan sebagai salah (membuang 'adalah' juga diterima).")
m=m.replace(pa,pa+" Pengecualian DBP: 'adalah tidak' + frasa adjektif (contoh: Keputusan itu adalah tidak adil) dibenarkan; jangan tandakan sebagai salah.")
m=m.replace(pq,"Jika jawapan tiada dalam teks, jawab tepat: Maklumat tersebut tidak dinyatakan dalam petikan yang diberikan. JANGAN guna pengetahuan luar atau hasil carian untuk mengisi maklumat yang tiada. Jika soalan melibatkan pengiraan asas (contoh: barang diterima, dihantar, rosak), kira langkah demi langkah hanya daripada nombor dalam teks, kemudian nyatakan dengan jelas jumlah baki dan sub-jumlah yang diminta (contoh: yang tidak rosak). Jawab ringkas dan langsung dalam Bahasa Melayu baku.")
open(A+'main.py','w').write(m)
F=A+'system_prompts.py'
t=open(F).read()
open(F,'w').write(t+'\n'+open(P+'extra18.txt').read())
print('PATCHED18')
