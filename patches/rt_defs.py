_PET_RE = _re_c.compile(r"\bpetikan\b|\bperenggan\b|teks yang diberikan|oleh pelajar yang|disebutkan dalam|dinyatakan oleh", _re_c.I)
_WX1 = _re_c.compile(r"\b(?:cuaca|ramalan\s+cuaca)\b", _re_c.I)
_WX2 = _re_c.compile(r"\b(?:hari\s+ini|sekarang|esok|malam\s+ini|minggu\s+ini)\b", _re_c.I)
WX_ANSWER = "Saya tidak mempunyai akses kepada data cuaca masa nyata, jadi saya tidak dapat memberikan keadaan cuaca terkini. Sila semak ramalan terkini daripada Jabatan Meteorologi Malaysia (MetMalaysia) di met.gov.my atau melalui aplikasi MyCuaca."
_PQA_CUE = _re_c.compile(r"\b(?:berdasarkan|baca|bacalah|rujuk)\b.{0,25}\b(?:petikan|teks|perenggan|ayat)\b", _re_c.I)
_PQA_QUOTE = _re_;]{;]')25,}["c.][^"compile(r'["
def _has_supplied_text(req):
    q = req.question or ''
    return bool(req.context) or bool(_PQA_QUOTE.search(q)) or bool(_re_c.search(r'\b(?:petikan|perenggan|teks)\s+(?:ini|berikut)\b', q, _re_c.I))
PQA_SYSTEM = '''/no_think
Anda menjawab soalan kefahaman berdasarkan TEKS yang diberikan pengguna dalam tanda petikan.
Peraturan: Jawab HANYA menggunakan maklumat dalam teks itu; jangan guna pengetahuan luar dan jangan reka maklumat. Jika jawapan tiada dalam teks, jawab: Maklumat itu tidak dinyatakan dalam teks yang diberikan. Jawab ringkas dan langsung dalam Bahasa Melayu baku.'''
DELEAK_SYSTEM = '''/no_think
Tugas: tulis semula JAWAPAN bagi SOALAN pengguna supaya semula jadi, langsung dan berguna dalam Bahasa Melayu baku. Pengguna TIDAK membekalkan sebarang teks atau petikan.
Peraturan:
- JANGAN sebut petikan, perenggan, teks, dalam petikan, berdasarkan petikan, dinyatakan oleh pelajar atau sebarang sumber rekaan. Jangan reka latar belakang tentang siapa yang menguji atau menyemak sesuatu.
- Kekalkan hanya fakta yang berguna dan berkaitan dengan soalan; buang butiran yang tidak relevan.
- Jika jawapan asal sebenarnya menyatakan bahawa maklumat tiada atau tidak dapat dipastikan, tulis: Saya tidak mempunyai maklumat yang mencukupi mengenai perkara itu. Kemudian beri satu cadangan ringkas jika sesuai.
- Jawab ringkas, tersusun dan jelas. Keluarkan jawapan sahaja.'''
async def _deleak(llm, model, q, a):
    out, _u = await asyncio.wait_for(llm.chat([model], [{'role': 'system', 'content': DELEAK_SYSTEM}, {'role': 'user', 'content': 'Soalan: ' + q + '\n\nJawapan asal: ' + a}], False), 15)
    out = (out or '').strip()
    return '' if (not out or _PET_RE.search(out)) else out
