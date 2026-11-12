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
_NUMS = {'satu': 1, 'dua': 2, 'tiga': 3, 'empat': 4, 'lima': 5}
def _counts(q):
    out = {}
    for m in _re_c.finditer(r"\b(satu|dua|tiga|empat|lima|\d+)\s+kesalahan(?:\s+(ejaan|imbuhan|tatabahasa))?", q or '', _re_c.I):
        t = m.group(1).lower()
        n = int(t) if t.isdigit() else _NUMS.get(t, 0)
        cat = (m.group(2) or '').lower()
        if not n:
            continue
        if cat in ('imbuhan', 'tatabahasa'):
            out['imbuhan'] = n
        elif cat == 'ejaan':
            out['ejaan'] = n
        else:
            out['imbuhan'] = out['ejaan'] = n
    return out
def _errors(sent):
    imb, eja = [], []
    for m in _re_c.finditer(r"\bmens(?!y)([aeiou][a-z]*)", sent, _re_c.I):
        imb.append((m.start(), m.group(0), 'meny' + m.group(1), 'awalan meN- + kata dasar berawalan s menjadi meny- (huruf s luluh)'))
    for m in _re_c.finditer(r"\bmemper(besar|kecil|luas|banyak|cepat|baik|lebar|panjang|pendek)kan\b", sent, _re_c.I):
        imb.append((m.start(), m.group(0), 'memper' + m.group(1), 'kata adjektif ' + m.group(1) + ' tidak menerima apitan memper-...-kan'))
    for m in _re_c.finditer(r"\bpara-para\b(?:\s+(\w+))?", sent, _re_c.I):
        imb.append((m.start(), m.group(0), 'para' + ((' ' + m.group(1)) if m.group(1) else ''), 'kata para sudah bermaksud jamak dan tidak boleh digandakan'))
    for m in _re_c.finditer(r"\bpedalaman\b(?=\s+(?:dasar|sungai|laut|tasik|terusan|alur))", sent, _re_c.I):
        imb.append((m.start(), m.group(0), 'Pendalaman' if m.group(0)[0].isupper() else 'pendalaman', 'proses menjadikan lebih dalam ialah pendalaman'))
    for m in _re_c.finditer(r"\b(di|ber|ter|me|pe)?(temuduga|temubual|temujanji|temuramah)\b", sent, _re_c.I):
        eja.append((m.start(), m.group(0), (m.group(1) or '').lower() + _COMP[m.group(2).lower()], 'kata majmuk ditulis dua perkataan; awalan dirangkaikan pada perkataan pertama'))
    for m in _re_c.finditer(r"\b(\d+)\s+an\b", sent):
        eja.append((m.start(), m.group(0), m.group(1) + '-an', 'angka + akhiran -an ditulis dengan tanda sempang'))
    for m in _re_c.finditer(r"\bkerja\s+sama\b", sent, _re_c.I):
        eja.append((m.start(), m.group(0), 'Kerjasama' if m.group(0)[0].isupper() else 'kerjasama', 'kata majmuk mantap ditulis satu perkataan'))
    for m in _re_c.finditer(r"\btanggung[\s-]+jawab\b", sent, _re_c.I):
        eja.append((m.start(), m.group(0), 'Tanggungjawab' if m.group(0)[0].isupper() else 'tanggungjawab', 'kata majmuk mantap ditulis satu perkataan'))
    for m in _re_c.finditer(r"\btempuh\b(?=\s+(?:masa|perkhidmatan|jawatan|tahun|bulan|minggu|hari|tertentu|kontrak|sah|pinjaman|pengajian|waktu|bayaran))", sent, _re_c.I):
        eja.append((m.start(), m.group(0), 'Tempoh' if m.group(0)[0].isupper() else 'tempoh', 'tempoh (jangka masa) ialah ejaan yang betul; tempuh bermaksud melalui atau menghadapi'))
    imb.sort()
    eja.sort()
    return [x[1:] for x in imb], [x[1:] for x in eja]
def _err_report(items, head):
    hl = (head or '').lower()
    want_i = ('imbuhan' in hl) or ('tatabahasa' in hl) or ('ejaan' not in hl)
    want_e = ('ejaan' in hl) or ('imbuhan' not in hl and 'tatabahasa' not in hl)
    cnt = _counts(head)
    imb, eja = [], []
    for lbl, txt in items:
        a, b = _errors(txt)
        imb += [(lbl,) + x for x in a]
        eja += [(lbl,) + x for x in b]
    if not imb and not eja:
        return None
    def blk(title, lst, key):
        n = cnt.get(key)
        found = len(lst)
        if n:
            lst = lst[:n]
        hdr = title + ((' (diminta %d, ditemui %d):' % (n, found)) if n else ':')
        body = '\n'.join('- ' + ((x[0] + ' ') if x[0] else '') + '%s -> %s (%s)' % x[1:] for x in lst) if lst else '- Tiada'
        return hdr + '\n' + body
    out = []
    if want_i:
        out.append(blk('Kesalahan imbuhan / tatabahasa', imb, 'imbuhan'))
    if want_e:
        out.append(blk('Kesalahan ejaan', eja, 'ejaan'))
    return '\n\n'.join(out)
