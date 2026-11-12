_TIDAK_V = frozenset('pergi datang hadir ada mahu boleh dapat akan pernah perlu lulus tahu hendak sempat jadi pulang balik tiba masuk keluar hantar siap'.split())
_PR_RE = re.compile(r"^(saya|aku|kami|kita|kamu|awak|anda)\s+((?:sudah|telah|akan|mesti|perlu|harus|belum|sedang|boleh|wajib|tidak|pernah)\s+)?(me\w+)\s+(.+?)\s*([.!?])?$", re.I)
_PR_STOP = re.compile(r"\s+(?:kepada|di|ke|pada|dengan|untuk|dalam|semalam|esok|tadi|kelmarin|minggu|bulan|tahun|hari|oleh|supaya|agar|kerana|sebelum|selepas|apabila|jika)\b", re.I)

def _deaffix(v):
    l = v.lower()
    for p in ("meny", "meng", "mem", "men", "me"):
        if l.startswith(p):
            r = l[len(p):]
            if p == "meny":
                return "s" + r if r[:1] in "aeiou" else r
            if p == "mem":
                return r if (r[:1] in "bfv" or r.startswith("per")) else "p" + r
            if p == "men":
                return r if r[:1] in "cdjz" else "t" + r
            return r
    return l

def _pasif_pron(sent):
    m = _PR_RE.match(sent.strip())
    if not m:
        return None
    pr, aux, vb, rest, end = m.group(1), (m.group(2) or ""), m.group(3), m.group(4), (m.group(5) or ".")
    if len(vb) < 5:
        return None
    mm = re.search(r"\b(?:itu|tersebut|ini)\b", rest, re.I)
    if mm:
        obj, tail = rest[:mm.end()], rest[mm.end():]
    else:
        ms = _PR_STOP.search(rest)
        obj, tail = (rest[:ms.start()], rest[ms.start():]) if ms else (rest, "")
    obj = obj.strip()
    if not obj:
        return None
    out = obj[:1].upper() + obj[1:] + " " + aux.lower() + pr.lower() + " " + _deaffix(vb) + tail + end
    return " ".join(out.split())
