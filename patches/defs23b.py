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
