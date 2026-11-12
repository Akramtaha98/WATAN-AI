_PQA_CUE2 = _re_c.compile(r"\b(?:berdasarkan|dalam|baca|bacalah|rujuk)\s+(?:petikan|teks|perenggan)\s+(?:di\s+bawah|di\s+atas|berikut|ini)\b", _re_c.I)
_ADJV = frozenset('mencukupi memuaskan menyeluruh menarik membimbangkan memberangsangkan menyakinkan'.split())
_PEM_NOTV = _PEM_NOTV | _ADJV
_PEM_ADJ = _PEM_ADJ | _ADJV
_OVR.append((_re_c.compile(r"\b(?:berita|isu|tajuk\s+utama)\s+(?:terkini|semasa|hari\s+ini|terbaru)\b|\b(?:harga|kadar)\s+(?:emas|saham|minyak|tukaran|ringgit)\b.{0,25}\b(?:hari\s+ini|sekarang|semasa)\b|\bskor\b.{0,30}\b(?:semalam|malam\s+tadi|hari\s+ini|sekarang)\b|\bkeputusan\s+(?:perlawanan|pilihan\s+raya|pertandingan)\b.{0,25}\b(?:semalam|malam\s+tadi|hari\s+ini)\b", _re_c.I), "Maaf, saya tidak dapat mengesahkan berita atau peristiwa semasa secara langsung. Sila semak sumber berita rasmi untuk maklumat terkini."))
