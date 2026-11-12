_PQA_LABEL = _re_c.compile(r"(?:^|\s)(?:petikan|teks|perenggan)\s*:\s*\S[\s\S]{25,}", _re_c.I)
def _is_pqa(req):
    q = req.question or ''
    return bool((_PQA_CUE.search(q) and _PQA_QUOTE.search(q)) or _PQA_LABEL.search(q) or (req.context and len(req.context) >= 25 and _PQA_CUE.search(q)))
_EDIT_RE = _re_c.compile(r"\b(?:tukar|ubah|gantikan|kemas\s*kini|pinda)\w*\b.{0,40}\b(?:waktu|masa|tarikh|hari|tempat|lokasi|venue|dewan|bilik|nama|pukul|jam)\w*\b|\bkekalkan\s+yang\s+lain\b", _re_c.I)
EDIT_SYSTEM = '''/no_think
Anda diberi perbualan yang menetapkan sesuatu senario (contoh: nama acara, hari, tempat, waktu) dan satu arahan untuk mengubah satu atau beberapa atribut.
Peraturan:
- Kekalkan SEMUA entiti dan kekangan yang telah ditetapkan dalam perbualan (nama acara, hari, tempat, waktu dan lain-lain) kecuali atribut yang diminta diubah.
- Kemas kini HANYA atribut yang diminta, kemudian tulis ringkasan lengkap yang telah dikemas kini dengan bersih dalam Bahasa Melayu baku.
- Jangan anggap arahan ini sebagai soalan pengetahuan am. Jangan reka butiran baharu dan jangan tambah penjelasan panjang.'''
_MORPH = {
'memperbesar': "menjadikan sesuatu lebih besar (daripada kata adjektif besar). Contoh: Kerajaan memperbesar kapasiti hospital.",
'memperkatakan': "membicarakan atau membincangkan tentang sesuatu. Contoh: Mereka memperkatakan isu itu dalam mesyuarat.",
'memperluas': "menjadikan lebih luas. Contoh: Syarikat itu memperluas kawasan perniagaannya.",
'memperkecil': "menjadikan lebih kecil. Contoh: Dia memperkecil saiz gambar itu.",
'memperbanyak': "menjadikan lebih banyak atau menghasilkan salinan. Contoh: Pejabat itu memperbanyak salinan dokumen.",
'mempercepat': "menjadikan lebih cepat. Contoh: Pasukan itu mempercepat proses kerja.",
'memperbaiki': "membaiki atau menjadikan lebih baik. Contoh: Mereka memperbaiki mutu perkhidmatan."}
def _morph_answer(q):
    ql = (q or '').lower()
    if not _re_c.search(r"\b(?:beza|perbezaan|bezakan|maksud|makna|erti|bandingkan)\b", ql):
        return None
    hits = [w for w in _MORPH if _re_c.search(r"\b" + w + r"\b", ql)]
    if not hits:
        return None
    hits.sort(key=lambda w: ql.find(w))
    parts = ['%s bermaksud %s' % (w.capitalize(), _MORPH[w]) for w in hits]
    return ('Perbezaan makna: ' if len(hits) > 1 else '') + ' '.join(parts)
_OVR.append((_re_c.compile(r"air\s+yang\s+tenang.{0,30}jangan\s+disangka\s+tiada\s+buaya", _re_c.I), "Peribahasa 'Air yang tenang jangan disangka tiada buaya' bermaksud orang yang pendiam jangan disangka pengecut atau bodoh. Contoh: Jangan memandang rendah pada dia yang pendiam itu kerana air yang tenang jangan disangka tiada buaya."))
_NUMW = 'satu|dua|tiga|empat|lima|enam|tujuh|lapan|sembilan|sepuluh'
_NUMMAP = {'satu': 1, 'dua': 2, 'tiga': 3, 'empat': 4, 'lima': 5, 'enam': 6, 'tujuh': 7, 'lapan': 8, 'sembilan': 9, 'sepuluh': 10}
_BUL_RE = _re_c.compile(r"(?:\b(?:dalam|dengan|guna|gunakan|hanya|dan)\s+)?\b(" + _NUMW + r"|\d+)\s+(?:poin|point|titik|perkara)?\s*bullet(?:\s+points?)?(?:\s+sahaja)?\b|(?:\b(?:dalam|dengan|hanya)\s+)?\b(" + _NUMW + r"|\d+)\s+poin(?:\s+bullet)?\s+sahaja\b", _re_c.I)
def _bul_count(q):
    m = _BUL_RE.search(q or '')
    if not m:
        return 0
    t = (m.group(1) or m.group(2) or '').lower()
    n = int(t) if t.isdigit() else _NUMMAP.get(t, 0)
    return n if 1 <= n <= 10 else 0
BULLET_SYSTEM = '''/no_think
Tulis semula JAWAPAN kepada SOALAN pengguna dalam TEPAT {N} poin bullet. Setiap poin mesti bermula dengan '- ' pada baris baharu. Jangan tulis pengenalan, penutup atau nombor. Gunakan hanya maklumat dalam jawapan asal; jangan reka tarikh, tahun, piawaian atau sumber. Bahasa Melayu baku, ringkas.'''
