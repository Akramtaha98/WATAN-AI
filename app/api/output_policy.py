"""CPU-only language identification and output presentation policy."""
from functools import lru_cache
import re
import unicodedata

MALAY_ONLY = 'WATAN AI hanya beroperasi dalam Bahasa Melayu. Sila kemukakan pertanyaan dan petikan dalam Bahasa Melayu.'
# Legacy name retained for callers; explicit supplied-text translation is supported.
TRANSLATION_DISABLED = 'Sila sertakan teks asal dan bahasa sasaran untuk terjemahan.'
OUTPUT_UNAVAILABLE = 'Jawapan belum dapat disahkan dalam Bahasa Melayu. Sila kemukakan semula soalan dengan lebih khusus.'
_MALAY = re.compile(r'\b(?:apa(?:kah)?|siapa(?:kah)?|mengapa|bagaimana(?:kah)?|bila(?:kah)?|mana(?:kah)?|berikan|bandingkan|bezakan|tentukan|senaraikan|terangkan|betulkah|adakah|pilih|maksud|fungsi|nyatakan|jelaskan|huraikan|ringkaskan|betulkan|semak|sunting|sila|tolong|soalan|petikan|teks|ayat|perkataan|ejaan|kata|frasa|contoh|pelajar|murid|makan|membawa|dibawa|diperlukan|perlu|syarat|perkhidmatan|permohonan|maklumat|sumber|diminta|diambil|kepada|terima kasih|salam|assalamualaikum|ialah|adalah|yang|untuk|tidak|bukan|daripada|berdasarkan|pendaftaran|pinjaman|selama|seminggu|perpustakaan|menyimpan|disimpan|dipamerkan|dicatatkan|diterbitkan|dinyatakan|dilaporkan|dijadualkan|berlangsung|dibuka|ditutup|dihantar|diterima|mengandungi|terdapat)\b',re.I)
_MALAY_COUNT = re.compile(r'\d+(?:[.,]\d+)*(?:\s+(?:buah|naskhah))?\s+(?:manuskrip|buku|judul|halaman|orang|hari|tahun|naskhah)[.!]?',re.I)
_FOREIGN_START = re.compile(r'^(?:what|why|how|when|where|who|which|please|can you|could you|explain|translate|hello|hi|thanks|thank you|bonjour|comment|pourquoi|hola|como|qué|que es|was ist|bitte)\b',re.I)


def clean_body(text: str, *, supplied_text: bool = False) -> str:
    from api.post_processor import strip_unverified_references
    if not supplied_text:
        text = strip_unverified_references(text)
    text=re.sub(r'<think\b[^>]*>[\s\S]*?(?:</think>|$)','',str(text),flags=re.I)
    text=re.sub(r'\[([^\]]*)\]\([^\n)]*\)',r'\1',text,flags=re.I)
    text=re.sub(r'<https?://[^>]+>|https?://[^\s<>]+|www\.[^\s<>]+','',text,flags=re.I)
    text=re.sub(r'(?mi)^\s*(?:Rujukan|Sumber)\s*:\s*[;, .]*$','',text)
    text=re.sub(r'(?m)^\s*(?:\d+[.)]|[-*+])\s*$','',text)
    return re.sub(r'\n{3,}','\n\n',text).strip()


_MY_FUNC = frozenset('apa apakah siapa siapakah kenapa kenapakah mengapa mengapakah bila bilakah bagaimana bagaimanakah macam macamana camana mana manakah berapa adakah betulkah boleh tolong terangkan jelaskan berikan senaraikan bezakan beza perbezaan maksud erti makna peribahasa pantun gurindam ungkapan simpulan bahasa ejaan baku kita kami saya aku awak anda kamu dia mereka ini itu yang dan atau untuk dengan dalam pada dari daripada ke di adalah ialah tidak bukan tak nak kena pasal sebab kerana jika kalau supaya agar sudah telah belum akan sedang masih lagi juga hanya sahaja semua setiap para beberapa antara oleh kepada tentang mengenai guna gunakan sebagai'.split())
_MY_QSTART = re.compile(r"^\W*(?:apa|apakah|siapa|siapakah|kenapa|mengapa|bila|bilakah|bagaimana|bagaimanakah|macam\s*mana|camana|berapa|mana|manakah|adakah|betulkah|boleh|tolong|terangkan|jelaskan|berikan|senaraikan|bezakan|pasal\s+apa|kat\s+mana|ke\s+mana|di\s+mana)\b", re.I)
def _malay_ratio(t):
    ws = [w.lower() for w in re.findall(r"[^\W\d_]+", t)]
    return (sum(1 for w in ws if w in _MY_FUNC) / len(ws)) if ws else 0.0
@lru_cache(maxsize=2048)
def is_malay(text: str) -> bool:
    plain=re.sub(r'https?://\S+','',str(text)).strip()
    if not plain:return True
    # Arabic/Jawi and all other non-Latin scripts are rejected without generation.
    if any(c.isalpha() and 'LATIN' not in unicodedata.name(c,'') for c in plain):
        _lat = ''.join(' ' if (c.isalpha() and 'LATIN' not in unicodedata.name(c,'')) else c for c in plain)
        return bool(_MY_QSTART.search(_lat) and len(re.findall(r'[^\W\d_]+', _lat)) >= 2 and _malay_ratio(_lat) >= 0.3)
    unquoted=re.sub(r'''['"“‘][^'"”’]*['"”’]''','',plain).strip()
    if _FOREIGN_START.search(unquoted or plain):return False
    _u = unquoted or plain
    _uw = re.findall(r'[^\W\d_]+', _u)
    if len(_uw) >= 2 and ((_MY_QSTART.search(_u) and _malay_ratio(_u) >= 0.3) or (len(_uw) >= 3 and _malay_ratio(_u) >= 0.35)):return True
    words=re.findall(r'[^\W\d_]+',plain,flags=re.U)
    if not words:return True
    if _MALAY_COUNT.fullmatch(plain):return True
    if _MALAY.search(unquoted or plain):
        # Detect foreign passages that merely mention a Malay term.
        if len(words)<=5:return True
        from langid import classify
        return classify(unquoted or plain)[0] in {'ms','id','tl'}
    if len(words)<=3 and all(w.istitle() or w.isupper() for w in words):return True
    from langid import classify
    return classify(unquoted or plain)[0]=='ms'


def request_rejection(question: str, context: str | None = None) -> str | None:
    if not is_malay(question) or (context and not is_malay(context)):return MALAY_ONLY
    if re.search(r'\b(?:terjemah(?:kan)?|translate)\b|(?:jawab|balas).{0,20}bahasa\s+(?:arab|inggeris|cina|jepun|perancis)',question,re.I):
        return TRANSLATION_DISABLED
    return None


def present_answer(text: str, *, supplied_text: bool = False) -> str:
    clean=clean_body(text, supplied_text=supplied_text)
    if _MALAY_COUNT.fullmatch(clean):
        clean = 'Jumlah yang dinyatakan ialah ' + clean.rstrip('.!') + '.'
    return clean if clean and is_malay(clean) else OUTPUT_UNAVAILABLE
