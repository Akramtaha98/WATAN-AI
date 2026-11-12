_QUOT_RE = _re_c.compile(_Q34 + r"([^" + _Q34 + r"]{5,2000})" + _Q34)
_CATAT_RE = _re_c.compile(r"^\W*(?:catat|rekodkan|rekod|ingat)\w*\s+(?:maklumat|butiran|perkara)\s+(?:ini|berikut)?\s*[:\-]?\s*(.+)$", _re_c.I | _re_c.S)
_TWO_RE = _re_c.compile(r"\bdua\s+(?:makna|maksud|tafsiran|erti)\b|\bketaksaan\b|\bayat\s+taksa\b", _re_c.I)
_DIS_RE = _re_c.compile(r"^\s*([A-Z]\w+)\s+(melihat|memerhati|mengintai|menengok)\s+([A-Z]?\w+)\s+dengan\s+(\w+(?:\s+\w+)?)\s*[.!]?\s*$")
def _disamb_tpl(s):
    m = _DIS_RE.match(s or '')
    if not m:
        return None
    a, v, b, n = m.groups()
    return '- Tafsiran 1: %s menggunakan %s untuk %s %s.\n- Tafsiran 2: %s %s %s yang membawa %s.' % (a, n, v, b, a, v, b, n)
DISAMB_SYSTEM = '''/no_think
Ayat yang diberikan mengandungi ketaksaan. Tulis TEPAT dua tafsiran yang benar-benar berbeza dari segi struktur sintaksis, setiap satu sebagai satu ayat baharu yang mengekalkan fakta, pelaku dan kata kerja asal. Jangan tambah objek, butiran, tempat atau suasana baharu dan jangan salin arahan ini.
Contoh: Ayat: Ali melihat Ahmad dengan teropong.
- Tafsiran 1: Ali menggunakan teropong untuk melihat Ahmad.
- Tafsiran 2: Ali melihat Ahmad yang membawa teropong.
Format tepat:
- Tafsiran 1: (ayat)
- Tafsiran 2: (ayat)'''
_MORPH['memperbesar'] = "menjadikan sesuatu lebih besar; ia ialah bentuk baku kerana kata dasarnya besar ialah kata adjektif, maka memper- sahaja sudah mencukupi. Contoh: Kerajaan memperbesar kapasiti hospital."
_MPK = {'besar': 'Kerajaan memperbesar kapasiti hospital.', 'kecil': 'Dia memperkecil saiz gambar itu.', 'luas': 'Syarikat itu memperluas kawasan perniagaannya.', 'banyak': 'Pejabat itu memperbanyak salinan dokumen.', 'cepat': 'Pasukan itu mempercepat proses kerja.'}
def _morph_answer(q):
    ql = (q or '').lower()
    if not _re_c.search(r"\b(?:beza|perbezaan|bezakan|maksud|makna|erti|bandingkan|banding)\b", ql):
        return None
    items = []
    for w in _MORPH:
        for m in _re_c.finditer(r"\b" + w + r"\b", ql):
            items.append((m.start(), '%s bermaksud %s' % (w.capitalize(), _MORPH[w])))
    for m in _re_c.finditer(r"\bmemper(besar|kecil|luas|banyak|cepat|baik|lebar|panjang|pendek)kan\b", ql):
        adj = m.group(1)
        ex = _MPK.get(adj, '')
        items.append((m.start(), '%s ialah bentuk tidak baku kerana kata adjektif %s tidak menerima apitan memper-...-kan; bentuk yang betul ialah memper%s.%s' % (m.group(0).capitalize(), adj, adj, (' Contoh betul: ' + ex) if ex else '')))
    if not items:
        return None
    items.sort()
    return ('Perbezaan: ' if len(items) > 1 else '') + ' '.join(t for _p, t in items)
_OVR.append((_re_c.compile(r"\b(?:nombor\s+telefon|no\.?\s*telefon|nombor\s+tel|e-?mel|emel)\b.{0,40}\b(?:ketua|pengarah|dr\.?|prof\w*|encik|puan|cik|tuan|datuk|setiausaha|pegawai)\b", _re_c.I), "Maaf, maklumat hubungan peribadi seperti nombor telefon atau e-mel seseorang tidak dapat disahkan daripada sumber yang tersedia dan tidak boleh saya berikan. Untuk urusan rasmi, sila hubungi Dewan Bahasa dan Pustaka melalui saluran rasmi di laman web dbp.gov.my."))
