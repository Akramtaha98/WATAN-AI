_ROMAN = r"(?:i{1,3}|iv|v|vi{0,3}|ix|x)"
_ITEM_MARK = _re_c.compile(r"\(\s*(?:" + _ROMAN + r"|[a-z]|\d+)\s*\)", _re_c.I)
def _split_marked(q):
    marks = list(_ITEM_MARK.finditer(q or ''))
    if len(marks) < 2:
        return '', []
    items = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(q)
        items.append((m.group(0).replace(' ', ''), q[m.end():end].strip()))
    return q[:marks[0].start()], items
_ERR_CUE = _re_c.compile(r"\b(?:kesalahan|kesilapan)\b", _re_c.I)
_P_EXPL = _re_c.compile(r"\bayat\s+(?:perintah|suruhan|permintaan|silaan|larangan)\b", _re_c.I)
_P_JENIS = _re_c.compile(r"\bjenis\s+ayat\b|\bklasifikasi\s+ayat\b", _re_c.I)
_P_2ND = _re_c.compile(r"^\W*(?:kamu|awak|anda|engkau)\b", _re_c.I)
_P_LAR = frozenset(['jangan', 'janganlah', 'usah', 'usahlah'])
_P_SIL = frozenset(['sila', 'silalah', 'jemput', 'jemputlah', 'sudilah', 'sudi'])
_P_MIN = frozenset(['tolong', 'tolonglah', 'minta', 'mohon'])
def _perintah(s):
    ws = _re_c.findall(r"[a-z]+", s.lower())
    for grp, jenis, ket in ((_P_LAR, 'Ayat Larangan', 'penanda larangan (jangan, janganlah, usah atau usahlah)'), (_P_SIL, 'Ayat Silaan', 'penanda jemputan (sila, silalah, jemput atau sudilah)'), (_P_MIN, 'Ayat Permintaan', 'penanda permintaan (tolong, minta atau mohon)')):
        for w in ws:
            if w in grp:
                return jenis, w, 'Ayat ini mengandungi %s, iaitu %s.' % (ket, w)
    return 'Ayat Suruhan', None, 'Ayat ini ialah perintah langsung tanpa penanda permintaan, silaan atau larangan.'
def _perintah_task(head, texts):
    if _P_EXPL.search(head or ''):
        return True
    if _P_JENIS.search(head or ''):
        return any(_perintah(t)[1] or (_P_2ND.search(t) and '?' not in t) for t in texts)
    return False
def _fmt_perintah(lbl, txt):
    j, w, why = _perintah(txt)
    return (lbl + ' ' if lbl else '') + 'Ayat: ' + txt.strip() + '\nJenis: ' + j + ('\nPenanda: ' + w if w else '') + '\nPenerangan: ' + why
_COMP = {'temuduga': 'temu duga', 'temubual': 'temu bual', 'temujanji': 'temu janji', 'temuramah': 'temu ramah'}
def _errors(sent):
    imb, eja = [], []
    for m in _re_c.finditer(r"\bmens(?!y)([aeiou][a-z]*)", sent, _re_c.I):
        imb.append((m.group(0), 'meny' + m.group(1), 'awalan meN- + kata dasar berawalan s menjadi meny- (huruf s luluh)'))
    for m in _re_c.finditer(r"\b(di|ber|ter|me|pe)?(temuduga|temubual|temujanji|temuramah)\b", sent, _re_c.I):
        pre = (m.group(1) or '').lower()
        eja.append((m.group(0), pre + _COMP[m.group(2).lower()], 'kata majmuk ditulis dua perkataan; awalan dirangkaikan pada perkataan pertama'))
    for m in _re_c.finditer(r"\b(\d+)\s+an\b", sent):
        eja.append((m.group(0), m.group(1) + '-an', 'angka + akhiran -an ditulis dengan tanda sempang'))
    return imb, eja
def _err_report(items, head):
    hl = (head or '').lower()
    want_i = ('imbuhan' in hl) or ('ejaan' not in hl)
    want_e = ('ejaan' in hl) or ('imbuhan' not in hl)
    imb, eja = [], []
    for lbl, txt in items:
        a, b = _errors(txt)
        imb += [(lbl,) + x for x in a]
        eja += [(lbl,) + x for x in b]
    if not imb and not eja:
        return None
    out = []
    if want_i:
        out.append('Kesalahan imbuhan:\n' + ('\n'.join('- %s %s -> %s (%s)' % x for x in imb) if imb else '- Tiada'))
    if want_e:
        out.append('Kesalahan ejaan:\n' + ('\n'.join('- %s %s -> %s (%s)' % x for x in eja) if eja else '- Tiada'))
    return '\n\n'.join(out)
