"""Task-aware ranking and conservative official-source gating for administrative RAG.

Boosts affect order, never overwrite vector similarity or evidence confidence.
Keyword matches are a retrieval aid, not proof that a document answers a query.
"""
from __future__ import annotations

import math
import re
import httpx
from collections.abc import Mapping, Sequence
from urllib.parse import urlparse

from api.system_prompts import TaskContract, task_contract

_DOCUMENT_ITEMS = re.compile(
    r"\b(?:mykad|mykid|mytentera|kad pengenalan|sijil kelahiran|pasport (?:lama|asal|terdahulu)|"
    r"borang|salinan|surat|dokumen sokongan|identity card|birth certificate|"
    r"application form|supporting documents?|proof of|previous passport)\b"
    r"|(?:شهادة|بطاقة|نسخة|استمارة|إثبات)", re.I,
)
_CONDITIONS = re.compile(
    r"\b(?:warganegara|berumur|umur|berdaftar|layak|kelayakan|pendapatan|pemastautin|"
    r"citizen|aged?|eligible|eligibility|income|resident|residency)\b|(?:يجب|يشترط|مواطن|عمر)", re.I,
)
_ACTIONS = re.compile(
    r"\b(?:hadir|isi|isikan|kemukakan|hantar|daftar|bayar|buat janji temu|"
    r"submit|complete|visit|register|pay|book an appointment)\b|(?:قدّم|قدم|املأ|احضر|سجّل)", re.I,
)
_GENERIC = frozenset('apakah apa bagaimana boleh sila senaraikan dokumen diperlukan untuk memohon permohonan syarat utama perkhidmatan ini itu senarai lengkap dan atau dengan yang ialah adalah ke di bagi pada malaysia malaysian documents document required requirements list application apply service what which how are the for to of and or please steps procedure prosedur langkah'.split())


def official_administrative_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        return parsed.scheme == "https" and parsed.username is None and parsed.password is None and (
            host == "gov.my" or host.endswith(".gov.my")
            or host == "ukm.my" or host.endswith(".ukm.my"))
    except (ValueError, TypeError):
        return False


def task_content(text: str, contract: TaskContract) -> bool:
    document_context = bool(re.search(
        r"\b(?:diperlukan|dikehendaki|perlu|wajib|required|must|senarai dokumen|dokumen permohonan)\b"
        r"|(?m:^\s*(?:[-*]|\d+[.)]|[a-z][)])\s+)|(?:المطلوبة|مطلوب)", text, re.I))
    return (not contract.documents or bool(_DOCUMENT_ITEMS.search(text)) and document_context) and (
        not contract.requirements or bool(_CONDITIONS.search(text))) and (
        not contract.procedure or bool(_ACTIONS.search(text)))


def _tokens(text: str) -> set[str]:
    tokens = set(re.findall(r"[^\W_]+", text.casefold(), re.UNICODE))
    if "passport" in tokens:
        tokens.discard("passport"); tokens.add("pasport")
    return tokens


def rerank_contexts(query: str, contexts: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    """Return copied contexts in rank order; administrative background-only hits drop.

    Default administrative source policy is Malaysian government/UKM HTTPS sites.
    Extend that server-side policy deliberately for other jurisdictions/agencies.
    """
    contract = task_contract(query)
    if not contract.administrative:
        return [dict(c) for c in contexts]
    topic = _tokens(query) - _GENERIC
    ranked: list[tuple[float, int, dict[str, object]]] = []
    for index, context in enumerate(contexts):
        body = str(context.get("snippet", context.get("text", "")))
        if not official_administrative_url(str(context.get("url", ""))) or not any(task_content(body, part) for enabled, part in (
                (contract.documents, TaskContract(documents=True)),
                (contract.requirements, TaskContract(requirements=True)),
                (contract.procedure, TaskContract(procedure=True))) if enabled):
            continue
        words = _tokens(str(context.get("title", "")) + " " + body)
        if topic and len(topic & words) < max(1, math.ceil(len(topic) / 2)):
            continue
        # Score normalized lexical/task features plus stable reciprocal original rank.
        boost = sum(bool(re.search(r"\b" + keyword + r"\b", body, re.I)) for keyword in ("dokumen", "syarat", "senarai"))
        boost += len(topic & words) / max(1, len(topic))
        ranked.append((float(boost) + 1 / (index + 1), index, dict(context)))
    return [c for _, _, c in sorted(ranked, key=lambda row: (-row[0], row[1]))]


# Registry is server-owned. Never fetch arbitrary model/user supplied URLs.
PASSPORT_SOURCE = 'https://www.imi.gov.my/index.php/perkhidmatan-utama/pasport/pasport-malaysia-antarabangsa/'


def passport_documents_query(query: str) -> bool:
    """Only document-list tasks for the explicitly named Malaysian service."""
    c = task_contract(query)
    return (c.documents and not c.requirements and not c.procedure
            and bool(re.search(r'\b(?:pasport|passport)\b', query, re.I))
            and bool(re.search(r'\bmalaysia(?:n)?\b', query, re.I))
            and not re.search(r'\b(?:edisi|edition|halaman|page|bayaran|fee|fees|caj|tarikh|date)\b', query, re.I))


def parse_passport_sections(markup: str) -> list[dict[str, object]]:
    """Copy WHOLE categorized lists, retaining exceptions and parent categories.

    This is a bounded adapter for the registered Immigration page, not a generic
    crawler. A missing category, changed layout or oversized list fails closed.
    No answer facts are stored in code. All wording comes from the live page.
    """
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(markup, 'html.parser')
    headings = [b.get_text(' ', strip=True) for b in soup.find_all('button')
                if re.match(r'^KATEGORI [A-D]\b', b.get_text(' ', strip=True))]
    if len(headings) != 4:
        return []
    sections: list[dict[str, object]] = []
    for letter in 'abcd':
        labels = [h for h in headings if h.startswith('KATEGORI '+letter.upper()+' ')]
        if len(labels) != 1:
            return []
        label = labels[0]
        panel = soup.find(id='content-'+letter)
        if panel is None:
            return []
        groups = panel.find_all('h3')
        if not groups:
            return []
        for number, heading in enumerate(groups):
            container = heading.parent
            items = container.find_all('li', recursive=True)
            # Some official sections use a paragraph rather than a document list.
            if not items:
                continue
            # Keep notes outside <li> as well: they can qualify the entire list.
            for item in items:
                if not item.get_text(' ', strip=True) or len(item.get_text(' ', strip=True)) > 900:
                    return []
            source_text = container.get_text('\n', strip=True)
            source_text = re.sub(r'(?m)^([a-z][)])\n', r'\1 ', source_text)
            body = label + '\n' + source_text
            if len(body) > 1150:
                return []  # Never silently truncate a required list.
            sections.append({'id': f'official-passport-{letter}-{number}', 'kind': 'web',
                'title': 'Pasport Malaysia Antarabangsa — '+label+' — '+heading.get_text(' ', strip=True),
                'url': PASSPORT_SOURCE, 'snippet': body, 'score': 0.0,
                'reference_type': 'official_complete_section'})
    return sections if sections and len(sections) <= 32 else []


async def fetch_passport_sections(client: httpx.AsyncClient) -> list[dict[str, object]]:
    """Fetch one allowlisted HTTPS page with bounded time/size; redirects rejected."""
    try:
        async with client.stream('GET', PASSPORT_SOURCE, timeout=8.0, follow_redirects=False) as response:
            if response.status_code != 200 or 'text/html' not in response.headers.get('content-type', ''):
                return []
            chunks: list[bytes] = []
            size = 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > 1_000_000:
                    return []
                chunks.append(chunk)
        return parse_passport_sections(b''.join(chunks).decode('utf-8', errors='replace'))
    except (TimeoutError, OSError, ValueError, httpx.HTTPError):
        return []
