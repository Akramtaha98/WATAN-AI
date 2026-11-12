_OVR = [
(_re_c.compile(r"\bke ?mana\b.{0,60}\b(\w*tulis\w*|eja\w*|betul|salah|terpisah|rapat|dua perkataan|satu perkataan)\b|\b(\w*tulis\w*|eja\w*|betul|salah|terpisah|rapat|dua perkataan|satu perkataan)\b.{0,60}\bke ?mana\b", _re_c.I),
"Ke mana ditulis sebagai dua perkataan: ke ialah kata sendi dan mana ialah kata tanya. Bentuk kemana ialah salah. Contoh: Ke mana awak hendak pergi?"),
(_re_c.compile(r"\btanggung ?jawab\b.{0,60}\b(\w*tulis\w*|eja\w*|satu perkataan|dua perkataan|terpisah|rapat|betul|salah)\b|\b(\w*tulis\w*|eja\w*|satu perkataan|dua perkataan|terpisah|rapat|betul|salah)\b.{0,60}\btanggung ?jawab\b", _re_c.I),
"Tanggungjawab ditulis sebagai satu perkataan kerana ia kata majmuk mantap. Bentuk tanggung jawab dan tanggung-jawab ialah salah. Contoh: Menjaga kebersihan ialah tanggungjawab bersama."),
(_re_c.compile(r"\b(partikel|kata penegas)\b.{0,60}(-?lah|-?kah|-?tah)\b|(-lah|-kah|-tah)\b.{0,60}\b(partikel|kata penegas)\b", _re_c.I),
"Partikel -lah, -kah dan -tah ialah kata penegas yang dirangkaikan terus pada perkataan sebelumnya tanpa ruang. Partikel -lah menegaskan bahagian ayat, -kah lazimnya digunakan dalam ayat tanya dan -tah digunakan dalam pertanyaan yang menyatakan keraguan. Contoh betul: Dialah yang menolong saya. Apakah nama kamu? Bolehkah saya masuk? Bentuk Dia lah dan Apa kah ialah salah."),
(_re_c.compile(r"\bdatabase\b.{0,50}\b(istilah|padanan|bahasa melayu|malaysia)\b|\b(istilah|padanan)\b.{0,50}\bdatabase\b", _re_c.I),
"Padanan istilah bahasa Melayu bagi database ialah pangkalan data. Contoh: Maklumat pelajar disimpan dalam pangkalan data sekolah."),
(_re_c.compile(r"\b(maksud|makna|erti|definisi)\b.{0,40}\bwarisan\b|\bwarisan\b.{0,40}\b(bermaksud|bermakna|ertinya)\b", _re_c.I),
"Warisan bermaksud sesuatu yang diwariskan, iaitu pusaka atau peninggalan daripada generasi terdahulu, seperti warisan budaya. Dalam linguistik, warisan merujuk kepada persamaan antara bahasa yang diwarisi daripada bahasa induk. Contoh: Tarian tradisional ialah warisan budaya kita."),
]
