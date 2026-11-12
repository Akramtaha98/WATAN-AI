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
