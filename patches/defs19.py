_Q34 = chr(34)
_QUOT_RE = _re_c.compile(_Q34 + r"([^" + _Q34 + r"]{5,300})" + _Q34)
_JUDGE_RE = _re_c.compile(r"\b(?:betul|salah|tepat|benar|semak|nilai|baku|gramatis)\b", _re_c.I)
_DISAMB_RE = _re_c.compile(r"\b(?:kekaburan|taksa|ambigu|kabur)\b", _re_c.I)
DISAMB_SYSTEM = '''/no_think
Ayat yang diberikan mengandungi kekaburan makna. Tulis dua tafsiran yang jelas, setiap satu sebagai satu ayat baharu yang mengekalkan fakta, pelaku dan kata kerja asal. Jangan tambah objek, butiran atau jarak baharu dan jangan salin arahan ini. Format tepat:
- Tafsiran 1: (ayat)
- Tafsiran 2: (ayat)'''
