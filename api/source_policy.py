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


def requested_title(query: str) -> str:
    subject=retrieval_subject(query)
    titles=re.findall(r'[\"“\']([^\"”\'\n]{12,220})[\"”\']',subject)
    titles=[t for t in titles if len(t.split())>=3]
    return titles[0] if titles else ''


def search_terms(query: str) -> str:
    subject=retrieval_subject(query)
    title=requested_title(query)
    if title:return title
    subject=re.sub(r'\b(?:apakah|berapakah|jelaskan|terangkan|bezakan|bandingkan|nyatakan|menurut|berdasarkan|laporan|jangan|sumber rasmi)\b',' ',subject,flags=re.I)
    return ' '.join(subject.split())[:240]


def comparison_subjects(query: str) -> list[str]:
    """Keep both explicitly supplied comparison subjects in retrieval."""
    head=retrieval_subject(query).split('?',1)[0].split('.',1)[0]
    match=re.search(r'\b(?:bezakan|bandingkan|perbezaan(?: antara)?)\s+(?:(fungsi|peranan|tugas)\s+)?(.{4,120}?)\s+dengan\s+(.{4,120})$',head,re.I)
    if not match:return []
    facet,left,right=match.groups()
    parts=[p.strip(' \"\'') for p in (left,right)]
    return [(facet+' ' if facet else '')+p for p in parts] if all(2<=len(p.split())<=16 for p in parts) else []



def wikipedia_article_url(url: str) -> bool:
    from urllib.parse import urlsplit, unquote
    try:
        parsed=urlsplit(url)
        if parsed.hostname != 'ms.wikipedia.org':return True
        title=unquote(parsed.path.removeprefix('/wiki/'))
        return parsed.path.startswith('/wiki/') and bool(title) and ':' not in title and not parsed.query
    except (ValueError, TypeError):return False


def source_matches_query(query: str, record: dict) -> bool:
    """Necessary relevance checks, not a substitute for evidence entailment.

    A named article and a news subject must survive retrieval. Dates are checked
    against retrieved publication metadata; an unrelated page cannot gain trust
    merely by coming from the right publisher.
    """
    if not wikipedia_article_url(str(record.get('url', ''))):
        return False
    subject = retrieval_subject(query)
    body = str(record.get('snippet', record.get('text', ''))).casefold()
    title = str(record.get('title', '')).casefold()
    if domains := publisher_domains(subject):
        if not matches_publisher(str(record.get('url', '')), domains):
            return False
    if attributed_source_query(subject):
        named = requested_title(subject)
        if named and named.casefold() not in title:
            return False
        phrase = re.search(r'''\b(?:frasa|binaan)(?:\s+(?:nama|adjektif|kerja))?\s+["“']([^"”']+)["”']''', subject, re.I)
        if phrase and phrase.group(1).casefold() not in body:
            return False
    if re.search(r'\bberita\b', subject, re.I):
        topic = re.search(r'\b(?:tentang|mengenai|berkaitan(?:\s+dengan)?)\s+(.+?)(?=\s+(?:pada|dalam|sepanjang|minggu|bulan|tahun|hari ini|terkini)\b|[.?!;]|$)', subject, re.I)
        if topic:
            terms = re.findall(r'[^\W_]+', topic.group(1).casefold())
            if terms and not all(re.search(r'\b'+re.escape(t)+r'\b', title+' '+body) for t in terms):
                return False
        # Require real publication metadata for explicitly current news. Do not
        # confuse today's crawl timestamp with the article publication date.
        if re.search(r'\b(?:terkini|semasa|hari ini|minggu ini|7 hari|tujuh hari)\b', subject, re.I):
            from datetime import datetime, timezone, timedelta
            value = record.get('published_at') or record.get('published_date') or record.get('date')
            try:
                date = datetime.fromisoformat(str(value).replace('Z','+00:00'))
                if date.tzinfo is None:
                    date = date.replace(tzinfo=timezone.utc)
                now = datetime.now(timezone(timedelta(hours=8)))
                midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
                lower = midnight if re.search(r'\bhari ini\b', subject, re.I) else midnight-timedelta(days=now.weekday()) if re.search(r'\bminggu ini\b', subject, re.I) else now-timedelta(days=7)
                if not lower <= date <= now+timedelta(minutes=5):
                    return False
            except (ValueError, TypeError):
                return False
        years = set(re.findall(r'\b(?:19|20)\d{2}\b', subject))
        dated = str(record.get('published_at') or record.get('published_date') or record.get('date') or '')
        if years and not any(y in dated for y in years):
            return False
    return True
