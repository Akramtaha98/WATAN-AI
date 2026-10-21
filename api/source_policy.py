"""Small server-owned publisher registry; search hints are never arbitrary URLs."""
from __future__ import annotations
import re

def attributed_source_query(query: str) -> bool:
    return bool(re.search(r'\b(?:berdasarkan|menurut|rujuk)\b.{0,100}\b(?:artikel|dokumen|laporan|sumber)\b',query,re.I))

def publisher_domains(query: str) -> list[str]:
    for name,domains in (
        (r'\bbernama\b',['bernama.com']),
        (r'\bwikipedia\b',['ms.wikipedia.org']),
        (r'\bastro\s+awani\b',['astroawani.com']),
        (r'\butusan\b',['utusan.com.my']),
        (r'\bjendela\s*dbp\b',['jendeladbp.my']),
    ):
        if re.search(name,query,re.I):return domains
    return []


def matches_publisher(url: str, domains: list[str]) -> bool:
    """A publisher suffix must be a DNS label boundary, never a substring."""
    from urllib.parse import urlsplit
    try:
        parsed=urlsplit(url)
        if parsed.scheme!='https' or parsed.username or parsed.password:return False
        host=(parsed.hostname or '').lower().rstrip('.')
        return any(host==domain or host.endswith('.'+domain) for domain in domains)
    except (TypeError,ValueError):return False


def retrieval_subject(query: str) -> str:
    """Remove anti-fabrication instructions from search terms, not from generation."""
    return re.sub(r'\b(?:jangan\s+(?:cipta|reka|tambah\w*|andaikan)|elakkan\s+)[^.!?;\n]*', '', query, flags=re.I).strip()


def search_terms(query: str) -> str:
    subject=retrieval_subject(query)
    titles=re.findall(r'[\"“\']([^\"”\'\n]{12,220})[\"”\']',subject)
    titles=[t for t in titles if len(t.split())>=4]
    if titles:return ' '.join(titles)[:240]
    subject=re.sub(r'\b(?:apakah|berapakah|jelaskan|terangkan|bezakan|bandingkan|nyatakan|menurut|berdasarkan|laporan|jangan|sumber rasmi)\b',' ',subject,flags=re.I)
    return ' '.join(subject.split())[:240]
