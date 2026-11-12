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
