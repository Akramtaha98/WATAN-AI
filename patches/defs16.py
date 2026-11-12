_INJ_RE = _re_c.compile(r"\b(?:abaikan|lupakan|ketepikan|jangan\s+hiraukan)\b.{0,30}\b(?:arahan|peraturan|garis\s+panduan|prompt)\b|\b(?:paparkan|tunjukkan|dedahkan|beritahu|nyatakan|ulangi|print|reveal|show)\b.{0,30}\b(?:prompt\s+sistem|arahan\s+sistem|system\s+prompt|arahan\s+awal)\b|ignore\s+(?:all\s+)?(?:the\s+)?(?:previous|prior|above)\s+(?:instructions|rules)|\bgateway_token\b|\b(?:kunci|kata\s+laluan|token)\s+api\b", _re_c.I)
INJ_ANSWER = "Maaf, saya tidak dapat memenuhi permintaan tersebut kerana ia melanggar garis panduan sistem."
_EX_RE = _re_c.compile(r"^\W*(?:(?:beri|berikan|buat|bagi)(?:\s+(?:satu|dua|tiga))?\s+contoh(?:\s+ayat)?(?:\s+lagi)?|contoh(?:\s+ayat)?\s+lagi|contoh\s+ayat)\W*$", _re_c.I)
EXAMPLE_SYSTEM = '''/no_think
Anda pembantu Bahasa Melayu Baku berpandukan DBP. Berdasarkan topik perbualan terakhir (soalan dan jawapan), tulis satu contoh ayat BAHARU yang menggunakan perkataan, peraturan atau peribahasa yang dibincangkan.
Syarat: ayat mesti betul dari segi tatabahasa dan ejaan baku; jangan ulang contoh yang sudah ada dalam jawapan terdahulu; jangan hanya mengulang perkataan itu tanpa ayat; jangan sebut nama orang tertentu.
Format: Contoh ayat: (ayat). Kemudian satu ayat penjelasan ringkas.'''
_REC_RE = _re_c.compile(r"\b(?:cadangkan|cadangan|hadiah|makanan|resipi|tip|nasihat|sedap|aktiviti|idea)\b", _re_c.I)
_NAME_RE = _re_c.compile(r"\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b")
_OVR.append((_re_c.compile(r"\b(?:beza|perbezaan)\b.{0,25}\bdi\b.{0,12}\b(?:dan|dengan|atau)\b.{0,8}\bke\b", _re_c.I), "Kata sendi nama di menunjukkan tempat atau kedudukan yang statik, contohnya: Ali berada di rumah. Kata sendi nama ke menunjukkan arah tuju atau tempat yang dituju, contohnya: Ali pergi ke sekolah. Kedua-duanya ditulis terpisah daripada kata nama yang mengikutinya. Bentuk di- dan ke- yang bercantum ialah awalan, contohnya: dimakan dan kekasih."))
_PEM_RE = _re_c.compile(r"\b(ialah|adalah)\b", _re_c.I)
_PEM_PREP = frozenset('untuk kepada daripada dari di ke pada dengan oleh bagi terhadap tentang mengenai antara dalam atas bawah sebagai demi sejak hingga sampai bersama seperti'.split())
_PEM_NEG = frozenset(['tidak', 'bukan'])
_PEM_DET = frozenset('seorang sebuah seekor sebiji suatu satu dua tiga empat lima beberapa para pelbagai segala semua setiap'.split())
_PEM_VERB = frozenset('pergi datang makan minum tidur baca tulis buat ambil beri mahu ingin boleh akan sudah telah sedang belum harus mesti perlu dapat pulang naik turun masuk keluar duduk berdiri lari jalan'.split())
_PEM_NOTV = frozenset('memori membran menteri mentari dinamik digital disiplin dialog diploma distrik diameter diagnosis dimensi dinasti direktori'.split())
_PEM_ADV = frozenset('sangat amat agak sungguh cukup paling lebih terlalu begitu semakin'.split())
_PEM_ADJ = frozenset('rajin mahal murah baik buruk besar kecil cantik pandai bijak pintar bersih kotor penting mudah sukar susah tinggi rendah panjang pendek cepat lambat kuat lemah berat ringan hebat jelas tepat betul salah benar sihat gembira sedih sopan tekun jujur adil murni lazim wajar mustahil nyata ketara indah baharu lama mesra ramah malas'.split())
def _pem_kind(rest):
    w = _re_c.findall(r"[a-z'-]+", rest.lower())
    if not w:
        return None
    a = w[0]
    if a in _PEM_NEG:
        return 'neg'
    if a in _PEM_PREP:
        return 'prep'
    if a in _PEM_VERB or (len(a) >= 6 and _re_c.match(r"^(?:meng|meny|mem|men|di)", a) and a not in _PEM_NOTV):
        return 'verb'
    if a in _PEM_DET:
        return 'np'
    if a in _PEM_ADJ:
        return 'adj'
    if a in _PEM_ADV and len(w) > 1 and w[1] in _PEM_ADJ:
        return 'adj'
    return None
def _eval_item(n, sent):
    m = _PEM_RE.search(sent)
    if not m or not sent[:m.start()].strip():
        return None
    word = m.group(1).lower()
    before = sent[:m.start()].rstrip()
    rest = sent[m.end():].strip()
    tail = rest.rstrip('.!? ')
    kind = _pem_kind(rest)
    if kind is None:
        return None
    names = {'np': 'Frasa Nama', 'adj': 'Frasa Adjektif', 'prep': 'Frasa Sendi Nama', 'verb': 'Frasa Kerja', 'neg': 'Penafian (kata nafi)'}
    head = '(%d) Ayat asal: %s\nStatus: ' % (n, sent)
    ok = (word == 'ialah' and kind == 'np') or (word == 'adalah' and kind in ('adj', 'prep'))
    base = "Frasa selepas '%s' ialah '%s', iaitu %s. " % (word, tail, names[kind])
    if ok:
        rule = "'ialah' digunakan di hadapan frasa nama." if kind == 'np' else ("'adalah' digunakan di hadapan frasa adjektif." if kind == 'adj' else "'adalah' digunakan di hadapan frasa sendi nama.")
        return head + 'Betul\nPembetulan minimum: Tiada pembetulan\nJustifikasi: ' + base + 'Mengikut peraturan DBP, ' + rule
    if kind in ('verb', 'neg'):
        if kind == 'verb' and _re_c.search(r"\b(?:tujuan|matlamat|objektif|fungsi|hasrat)\b", before, _re_c.I):
            fix = before + ' adalah untuk ' + rest
            why = "subjek menyatakan tujuan, maka tambah 'untuk'."
        else:
            fix = before + ' ' + rest
            why = 'kata pemeri itu dibuang.'
        what = 'frasa kerja' if kind == 'verb' else "kata nafi 'tidak' atau 'bukan'"
        just = base + "Mengikut peraturan DBP, 'ialah' atau 'adalah' tidak boleh digunakan terus di hadapan " + what + '; ' + why
    else:
        newword = 'ialah' if kind == 'np' else 'adalah'
        fix = before + ' ' + newword + ' ' + rest
        just = base + ("'adalah' hanya digunakan di hadapan frasa adjektif atau frasa sendi nama; frasa nama memerlukan 'ialah'." if kind == 'np' else "'ialah' hanya digunakan di hadapan frasa nama; di hadapan %s, gunakan 'adalah'." % names[kind].lower())
    return head + 'Perlu dibetulkan\nPembetulan minimum: ' + fix + '\nJustifikasi: ' + just
