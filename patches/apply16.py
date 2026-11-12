W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/'
rd=lambda n: open(P+n).read().rstrip('\n')
m=open(A+'main.py').read()
a1='def create_app(settings: Optional[Settings] = None'
a2='            return ChatResponse(answer=CRISIS_ANSWER, intent="SAFETY_CRISIS", model_used="none", retrieval_source="safety_guard", response_time_ms=0)\n'
a3='elif _needs_ctx(_cq):'
a4='if _FU_SHORT.search(_cq.strip()) or (requires_context(_cq) and not _is_complete_query(_cq)):'
a5='async def _one(_n, _t):\n'
a6='if _PET_RE.search(_out.answer or "") and _out.retrieval_source not in ("user_passage", "user_text") and not _has_supplied_text(req):'
a7='- Kekalkan hanya fakta yang berguna dan berkaitan dengan soalan; buang butiran yang tidak relevan.'
a8="Contoh SALAH: 'Setiap murid-murid'. Kata setiap sudah membawa maksud jamak. Betul: 'Setiap murid' atau 'Murid-murid'."
for a in (a1,a2,a3,a4,a5,a6,a7,a8): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,rd('defs16.py')+'\n'+a1)
m=m.replace(a2,a2+open(P+'inj_guard.py').read())
m=m.replace(a3,rd('ex_new.txt').lstrip())
m=m.replace(a4,'if _FU_SHORT.search(_cq.strip()) or (requires_context(_cq) and not _is_complete_query(_cq) and not _has_supplied_text(req)):')
m=m.replace(a5,a5+' '*20+'_d = _eval_item(_n, _t)\n'+' '*20+'if _d:\n'+' '*24+'return _d\n')
m=m.replace(a6,'if (_PET_RE.search(_out.answer or "") or (_REC_RE.search(req.question or "") and _NAME_RE.search(_out.answer or ""))) and _out.retrieval_source not in ("user_passage", "user_text") and not _has_supplied_text(req):')
m=m.replace(a7,a7+'\n- JANGAN sebut nama orang, watak atau individu tertentu daripada jawapan asal; beri cadangan atau penjelasan umum sahaja.')
m=m.replace(a8,a8+" Jamak berulang yang berdiri sendiri, contohnya 'Guru-guru itu' atau 'Murid-murid itu', ialah BETUL dan JANGAN ditandakan sebagai salah. Tandakan hanya apabila digabungkan dengan penentu jamak seperti setiap, semua, para atau beberapa.")
open(A+'main.py','w').write(m)
F=A+'system_prompts.py'
t=open(F).read()
o9="'kerjasama' ditulis satu perkataan bagi kerjasama rasmi yang mantap; 'kerja sama' ditulis dua perkataan bagi maksud am bekerja bersama."
assert t.count(o9)==1,t.count(o9)
open(F,'w').write(t.replace(o9,"'kerjasama' WAJIB ditulis sebagai satu perkataan dalam semua konteks."))
print('PATCHED16')
