_FU_SHORT = _re_c.compile(r"^\W*(?:mengapa|kenapa|bagaimana(?:\s+pula)?|apa\s+maksudnya|maksudnya|apa\s+ertinya|contoh\s+lagi|(?:beri|berikan)(?:\s+(?:satu|dua|tiga))?\s+contoh(?:\s+ayat)?(?:\s+lagi)?|terangkan\s+lagi|jelaskan\s+lagi|sebab\s+apa|mengapa\s+begitu|kenapa\s+begitu)\W*$", _re_c.I)
_FU_DEP = _re_c.compile(r"\b(?:dia|ia|beliau|mereka|itu|ini|tersebut|tadi|lagi|pula)\b|\w+nya\b", _re_c.I)
def _needs_ctx(q):
    q = (q or "").strip()
    if len(q.split()) > 9 or _is_complete_query(q):
        return False
    return bool(_FU_SHORT.search(q) or _FU_DEP.search(q) or requires_context(q))
CTX_SYSTEM = '''/no_think
Tugas: tulis semula SOALAN TERAKHIR pengguna menjadi satu soalan penuh yang berdiri sendiri dalam Bahasa Melayu, menggunakan hanya entiti, ayat atau topik daripada perbualan sebelumnya.
Peraturan:
- Selesaikan kata ganti dan rujukan (dia, ia, beliau, mereka, itu, ini, tersebut, tadi, ayat tadi, soalan sebelum ini) kepada rujukan sebenar dalam perbualan.
- Jika soalan terakhir sudah lengkap, atau ialah topik baharu yang tidak berkaitan, ulang soalan itu tanpa perubahan.
- Jika ayat atau teks tertentu dirujuk, salin ayat itu betul-betul dalam tanda petikan dalam soalan baharu.
- Jangan jawab soalan. Jangan tambah fakta atau maklumat baharu.
- Jika rujukan tidak dapat ditentukan daripada perbualan, tulis tepat: TIDAK_JELAS
Keluarkan soalan sahaja, tanpa pengenalan atau penjelasan.'''
async def _ctx_rewrite(llm, model, history, q):
    turns = []
    for h in history[-4:]:
        who = 'Pengguna' if h.get('role') == 'user' else 'Pembantu'
        turns.append('%s: %s' % (who, ' '.join(str(h.get('content', '')).split())[:400]))
    msg = 'Perbualan:\n' + '\n'.join(turns) + '\n\nSoalan terakhir: ' + q
    out, _u = await asyncio.wait_for(llm.chat([model], [{'role': 'system', 'content': CTX_SYSTEM}, {'role': 'user', 'content': msg}], False), 12)
    out = ' '.join((out or '').split()).strip().strip('"')
    return _re_c.sub(r'^(?:Soalan(?: penuh)?|Jawapan)\s*:\s*', '', out, flags=_re_c.I)
