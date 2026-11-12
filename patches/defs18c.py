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
