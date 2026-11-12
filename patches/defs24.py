_FIX_LEX = [
    (r"\bbekerja\s+sama\b", "bekerjasama", re.I),
    (r"\bkerja\s+sama\b", "kerjasama", re.I),
    (r"\btanggung[\s-]+jawab\b", "tanggungjawab", re.I),
    (r"\burusetia\b", "urus setia", re.I),
    (r"\bgambarajah\b", "gambar rajah", re.I),
    (r"\baturcara\b", "atur cara", re.I),
    (r"\b(di|ber|ter|me|pe)?temu(duga|bual|janji|ramah)\b", None, re.I),
    (r"\b(\d+)\s+an\b", None, re.I),
    (r"\bmenselesaikan\b", "menyelesaikan", re.I),
    (r"\bmensasarkan\b", "menyasarkan", re.I),
    (r"\bpara-para\b", "para", re.I),
    (r"\bmemperbesarkan\b", "memperbesar", re.I),
    (r"\bpedalaman(?=\s+(?:dasar|sungai|laut|tasik|terusan))", "pendalaman", re.I),
    (r"\btempuh(?=\s+(?:masa|perkhidmatan|jawatan|tahun|bulan|minggu|hari|tertentu|kontrak|sah|pinjaman|pengajian|waktu|bayaran|pembelajaran|terdekat))", "tempoh", re.I),
    (r"\bada\s+dengan(?=\s+(?:Cikgu|Encik|Puan|Tuan|Dr|Prof|Pn|En)\b)", "ada pada", re.I),
    (r"\bdi\s+hari(?=\s+(?:Isnin|Selasa|Rabu|Khamis|Jumaat|Sabtu|Ahad|raya|ini|jadi))", "pada hari", re.I),
    (r"\bke(?=\s+(?:pihak|Encik|Puan|Cikgu|Tuan|jabatan|pengarah|pengurus|guru|ibu|bapa|Dr|Prof)\b)", "kepada", re.I),
]

def _fix_item(sent):
    out = sent
    ch = []
    for pat, rep, fl in _FIX_LEX:
        def _r(m, rep=rep):
            g0 = m.group(0)
            if rep is None:
                if m.re.pattern.startswith("\\b(\\d"):
                    new = m.group(1) + "-an"
                else:
                    new = (m.group(1) or "") + "temu " + m.group(2)
            else:
                new = rep
            if g0[:1].isupper():
                new = new[:1].upper() + new[1:]
            if new != g0:
                ch.append((g0, new))
            return new
        out = re.sub(pat, _r, out, flags=fl)
    return out, ch

def _fix_list(items):
    blocks = []
    for l, t in items:
        fx, ch = _fix_item(t)
        if ch:
 " + b for a, b in ch)
            blocks.append(str(l) + " " + t + "\nStatus: Perlu dibetulkan\nPembetulan: " + fx + "\nJustifikasi: " + det)
        else:
            blocks.append(str(l) + " " + t + "\nStatus: Betul\nJustifikasi: Tiada kesalahan ejaan, imbuhan atau kata sendi dikesan.")
    return "\n\n".join(blocks)

_PASIF_SYS = ("Anda penukar ayat Bahasa Melayu mengikut Tatabahasa Dewan. Tukarkan SATU ayat sahaja mengikut arahan. "
    "Peraturan ayat pasif: jika pelaku ialah kata ganti nama diri pertama atau kedua (saya, aku, kami, kita, kamu, awak, anda), "
    "gunakan struktur Objek + kata bantu + kata ganti nama + kata kerja dasar tanpa imbuhan, contoh: "
    "Saya menghantar borang itu semalam -> Borang itu sudah saya hantar semalam; "
    "Kamu mesti menyiapkan tugasan tersebut -> Tugasan tersebut mesti kamu siapkan. "
    "Jangan gunakan di-...-oleh untuk kata ganti nama pertama atau kedua. "
    "Untuk pelaku orang ketiga gunakan di-...-oleh, contoh: Pihak polis telah menahan suspek itu -> Suspek itu telah ditahan oleh pihak polis. "
    "Jika diminta ayat aktif, tukar sebaliknya. Keluarkan ayat hasil sahaja, tanpa penjelasan, tanpa tanda petikan.")
_PASH_RE = re.compile(r"\b(?:pasif|aktif)\b", re.I)
_FIXH_RE = re.compile(r"\b(?:betulkan|ejaan|kata\s+sendi|semak)\b", re.I)
_NOFIX_RE = re.compile(r"\b(?:kesalahan|ialah|adalah|pemeri|perintah|pasif|aktif|kenal\s+pasti)\b", re.I)
