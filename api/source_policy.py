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
