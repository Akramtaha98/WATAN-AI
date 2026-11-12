_KS = r"(?:\w*tulis\w*|menulis|mengeja|dieja|ejaan|eja|betul|salah|satu perkataan|dua perkataan|terpisah|bercantum|rapat)"
_OVR.append((_re_c.compile(r"\bkerja\s*sama\b.{0,60}\b" + _KS + r"\b|\b" + _KS + r"\b.{0,60}\bkerja\s*sama\b", _re_c.I), "Kerjasama ditulis sebagai satu perkataan kerana ia kata majmuk mantap. Bentuk kerja sama ialah salah. Contoh: Kerjasama antara ahli amat penting."))
