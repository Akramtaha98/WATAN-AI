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
