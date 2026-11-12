"""Task-aware ranking and conservative official-source gating for administrative RAG.

Boosts affect order, never overwrite vector similarity or evidence confidence.
Keyword matches are a retrieval aid, not proof that a document answers a query.
"""
from __future__ import annotations

import math
import asyncio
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
    """Bounded official fetch; retry one transient failure, never bypass a denial."""
    for attempt in range(2):
        try:
            async with client.stream('GET', PASSPORT_SOURCE, timeout=8.0, follow_redirects=False) as response:
                if response.status_code >= 500:
                    if attempt==0:
                        await asyncio.sleep(0.2)
                        continue
                    return []
                if response.status_code != 200 or 'text/html' not in response.headers.get('content-type', ''):
                    return []
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > 1_000_000:return []
                    chunks.append(chunk)
            return parse_passport_sections(b''.join(chunks).decode('utf-8', errors='replace'))
        except (TimeoutError, OSError, ValueError, httpx.HTTPError):
            if attempt==0:await asyncio.sleep(0.2)
    return []


class PassportSelection:
    """A source-derived selection or a targeted clarification, never guessed facts."""
    def __init__(self, contexts: list[dict[str, object]], clarification: str = "") -> None:
        self.contexts = contexts
        self.clarification = clarification


def select_passport_sections(query: str, contexts: Sequence[Mapping[str, object]]) -> PassportSelection:
    """Filter complete source groups and explicitly out-of-scope list items.

    No requirement wording is generated. Whole labelled renewal items may be
    excluded for a first application, but notes, exceptions and unlabelled items
    remain. A fresh selection can be reproduced from source_snippet during final
    validation. Unknown/conflicting profiles or unequal birth-category lists ask
    for clarification rather than flattening all categories into one requirement.
    """
    rows = [dict(c) for c in contexts]
    if not rows:
        return PassportSelection([])
    for row in rows:
        if (row.get('url') != PASSPORT_SOURCE or row.get('reference_type') != 'official_complete_section'
                or not str(row.get('id', '')).startswith('official-passport-')):
            return PassportSelection([])
        row['snippet'] = str(row.get('source_snippet', row.get('snippet', '')))
    q = query.casefold()
    # Asking for an official SOURCE does not request an official passport class.
    q = re.sub(r'\b(?:sumber|rujukan|laman|maklumat)\s+rasmi\b', '', q)
    mode_text = re.sub(r'\b(?:bukan|tanpa) (?:permohonan )?pembaharuan\b', '', q)
    first = bool(re.search(r'\b(?:kali pertama|pertama kali|permohonan (?:yang )?pertama)\b', mode_text))
    renewal = bool(re.search(r'\b(?:pembaharuan|memperbaharui|perbaharui)\b', mode_text))
    if first and renewal:
        return PassportSelection([], 'Adakah anda memerlukan dokumen permohonan kali pertama atau pembaharuan pasport? Sila nyatakan satu jenis permohonan.')
    if not first and not renewal:
        return PassportSelection([], 'Adakah permohonan pasport ini kali pertama atau pembaharuan? Sila nyatakan juga umur atau kategori pemohon.')
    specials = [label for pattern, label in (
        (r'\b(?:tentera|mytentera)\b', 'Tentera'), (r'\bpolis\b', 'Polis'),
        (r'\b(?:oku|orang kurang upaya)\b', 'Orang Kurang Upaya'),
        (r'\b(?:jemaah haji|tabung haji)\b', 'Jemaah Haji'),
        (r'\banak angkat\b', 'Anak Angkat'), (r'\bwarga emas\b', 'Warga Emas'),
    ) if re.search(pattern, q)]
    if len(specials) > 1:
        return PassportSelection([], 'Sila nyatakan kategori pemohon yang hendak disemak terlebih dahulu kerana beberapa kategori khusus disebut.')
    ages = [int(n) for n in re.findall(r'\b(\d{1,3})\s*tahun\b', q)]
    if len(set(ages)) > 1 or re.search(r'\bbukan (?:dewasa|kanak-kanak)\b', q):
        return PassportSelection([], 'Sila nyatakan umur sebenar dan kategori pemohon pasport.')
    age = ages[0] if ages else None
    adult = bool(re.search(r'\bdewasa\b', q)) or age is not None and age >= 18
    minor = bool(re.search(r'\b(?:kanak-kanak|bawah 18 tahun)\b', q)) or age is not None and age < 18
    # The bound in "bawah 18 tahun" is not the applicant's actual age.
    if re.search(r'\bbawah 18 tahun\b', q):
        adult = bool(re.search(r'\bdewasa\b', q))
    if adult and minor:
        return PassportSelection([], 'Sila nyatakan satu kategori umur pemohon supaya senarai dokumen tidak bercampur.')
    if age is not None and age >= 60 and not specials:
        specials = ['Warga Emas']
    if not (adult or minor or specials):
        return PassportSelection([], 'Sila nyatakan umur atau kategori pemohon, contohnya dewasa atau kanak-kanak, untuk memilih senarai dokumen yang berkenaan.')
    # Do not silently map an unhandled special situation onto an ordinary list.
    if not specials and re.search(r'\b(?:haji|pelajar|diplomatik|rasmi|pengecualian|meninggal|bercerai|berkahwin|penjaga|tidak dapat dikesan|lucut)\b', q):
        return PassportSelection([], 'Sila nyatakan kategori khusus pemohon dan keadaan permohonannya supaya syarat kategori lain tidak digunakan.')
    birth_in = bool(re.search(r'\blahir (?:di )?dalam negara\b|\blahir di malaysia\b', q))
    birth_out = bool(re.search(r'\blahir (?:di )?luar negara\b', q))
    if birth_in and birth_out:
        return PassportSelection([], 'Adakah pemohon lahir di dalam atau di luar negara? Sila nyatakan satu kategori.')
    selected = []
    for row in rows:
        lines = str(row['snippet']).splitlines()
        if len(lines) < 3:
            return PassportSelection([])
        category, heading = lines[:2]
        if specials:
            if specials[0].casefold() not in heading.casefold():
                continue
            if 'Di Bawah 18 Tahun' in category and not minor:
                return PassportSelection([], 'Kategori khusus yang dipilih dalam sumber adalah bagi pemohon di bawah 18 tahun. Sila sahkan umur pemohon.')
            if '18 Tahun & Ke Atas' in category and minor:
                return PassportSelection([], 'Umur pemohon tidak sepadan dengan kategori dewasa yang dipilih. Sila sahkan umur dan kategori pemohon.')
            lower_bound = re.search(r'(\d+)\s*Tahun\s*(?:dan\s*|&\s*)?Ke\s*Atas',heading,re.I)
            if age is not None and lower_bound and age < int(lower_bound.group(1)):
                return PassportSelection([], 'Umur pemohon tidak sepadan dengan had umur kategori sumber. Sila sahkan umur dan kategori pemohon.')
        else:
            age_matches = ('18 Tahun & Ke Atas' in category if adult else 'Di Bawah 18 Tahun' in category)
            if not age_matches or heading not in ('Lahir Dalam Negara', 'Lahir Luar Negara'):
                continue
        if heading in ('Lahir Dalam Negara', 'Lahir Luar Negara'):
            if birth_in and heading != 'Lahir Dalam Negara' or birth_out and heading != 'Lahir Luar Negara':
                continue
        kept = lines[:2]
        for line in lines[2:]:
            if adult and re.match(r'^[a-z][)]\s', line) and re.search(
                    r'\(Pemohon yang berumur di bawah 18 tahun[^)]*\)\s*[;.,]*$',line,re.I):
                continue  # The source explicitly limits this whole item to minors.
            if first and re.match(r'^[a-z][)]\s', line) and re.search(r'\(\s*Pembaharuan\s*\)', line,re.I):
                continue
            if renewal and re.match(r'^[a-z][)]\s', line) and re.search(r'\(\s*(?:Permohonan )?kali pertama\s*\)', line,re.I):
                continue
            kept.append(line)
        if not any(re.match(r'^[a-z][)]\s', line) for line in kept[2:]):
            return PassportSelection([])
        row['source_snippet'] = str(row['snippet'])
        row['snippet'] = '\n'.join(kept)
        selected.append(row)
    birth_groups = [r for r in selected if str(r['snippet']).splitlines()[1] in ('Lahir Dalam Negara','Lahir Luar Negara')]
    if len(birth_groups) > 1 and not birth_in and not birth_out:
        if len({tuple(str(r['snippet']).splitlines()[2:]) for r in birth_groups}) > 1:
            return PassportSelection([], 'Adakah pemohon lahir di dalam atau di luar negara? Senarai dokumen sumber berbeza mengikut kategori tersebut.')
    return PassportSelection(selected)
