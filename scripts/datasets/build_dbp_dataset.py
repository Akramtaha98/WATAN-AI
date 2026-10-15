#!/usr/bin/env python3
"""
WARISAN high-quality dataset builder (async)  -  needs scrape_dbp.py in the same folder.

Pipeline
  crawl : async, rate-limited crawl of every category on PrPM Khidmat Nasihat  -> raw_dbp.jsonl
  clean : normalise, filter (<15 words, corrupted, truncated), semantic dedupe -> clean_dbp.jsonl
  cot   : teacher-LLM chain-of-thought citing Tatabahasa Dewan / Kamus Dewan   -> cot_cache.jsonl
  build : join + write Unsloth JSONL                                           -> dbp_high_quality_5k.jsonl
  all   : crawl + clean + cot + build        audit : print random samples for manual checking

Install : pip install httpx beautifulsoup4 lxml tqdm numpy scikit-learn
          pip install sentence-transformers      (recommended: BGE-M3 semantic dedupe; TF-IDF fallback otherwise)
Teacher : any OpenAI-compatible server (e.g. your vLLM on :8091 serving qwen2.5-32b-instruct)

Examples
  python scripts/datasets/build_dbp_dataset.py crawl --max-pages 2000
  python scripts/datasets/build_dbp_dataset.py clean
  python scripts/datasets/build_dbp_dataset.py cot --base-url http://localhost:8091/v1 --model qwen2.5-32b-instruct
  python scripts/datasets/build_dbp_dataset.py build --target 5000
  python scripts/datasets/build_dbp_dataset.py all --base-url http://localhost:8091/v1 --model qwen2.5-32b-instruct
Every stage is resumable: re-running skips what is already done.
"""
import argparse
import asyncio
import hashlib
import html as htmllib
import json
import logging
import random
import re
import sys
import time
import unicodedata
import urllib.robotparser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import httpx
import numpy as np
from bs4 import BeautifulSoup
from tqdm import tqdm

from scrape_dbp import SYSTEM_PROMPT, START_URL, USER_AGENTS, next_url, parse_page

log = logging.getLogger("warisan")
CATEGORIES = ["Tatabahasa", "Ejaan", "Istilah", "Makna", "Penggunaan Kata", "Penyemakan dan penterjemahan", "Lain-lain"]


# =============================================================== async fetching
class RateLimiter:
    """Global politeness: at most one request per `min_interval` seconds (with jitter)."""

    def __init__(self, min_interval):
        self.min, self._next, self._lock = min_interval, 0.0, asyncio.Lock()

    async def wait(self):
        async with self._lock:
            now = time.monotonic()
            delay = max(0.0, self._next - now)
            self._next = max(now, self._next) + self.min * random.uniform(0.8, 1.4)
        if delay:
            await asyncio.sleep(delay)


class AsyncFetcher:
    def __init__(self, min_interval=1.5, retries=5, concurrency=4, respect_robots=True, timeout=30):
        self.client = httpx.AsyncClient(timeout=timeout, follow_redirects=True,
                                        headers={"Accept-Language": "ms-MY,ms;q=0.9,en;q=0.8"})
        self.sem, self.limiter = asyncio.Semaphore(concurrency), RateLimiter(min_interval)
        self.retries, self.respect_robots, self.robots = retries, respect_robots, None

    async def init_robots(self, base):
        if not self.respect_robots:
            return
        try:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(urljoin(base, "/robots.txt"))
            await asyncio.to_thread(rp.read)
            self.robots = rp
        except Exception as e:
            log.warning("robots.txt unreadable (%s); continuing", e)

    async def get(self, url):
        return await self.request("GET", url)

    async def request(self, method, url, data=None):
        if self.robots and not self.robots.can_fetch("*", url):
            log.error("Blocked by robots.txt: %s (--ignore-robots only with permission)", url)
            return None
        async with self.sem:
            for attempt in range(1, self.retries + 1):
                await self.limiter.wait()
                try:
                    r = await self.client.request(method, url, data=data, headers={"User-Agent": random.choice(USER_AGENTS)})
                    if r.status_code == 200:
                        return r.text
                    if r.status_code in (429, 500, 502, 503, 504):
                        ra = r.headers.get("Retry-After")
                        back = float(ra) if ra and ra.isdigit() else min(60, 2 ** attempt + random.random())
                        log.warning("HTTP %s %s (try %d/%d) wait %.1fs", r.status_code, url, attempt, self.retries, back)
                        await asyncio.sleep(back)
                        continue
                    log.error("HTTP %s %s - giving up", r.status_code, url)
                    return None
                except (httpx.TimeoutException, httpx.TransportError) as e:
                    back = min(60, 2 ** attempt + random.random())
                    log.warning("%s %s (try %d/%d) wait %.1fs", type(e).__name__, url, attempt, self.retries, back)
                    await asyncio.sleep(back)
        return None

    async def close(self):
        await self.client.aclose()


# =============================================================== crawling
def discover_seeds(html, base):
    """Find category entry points: links or <select> options named like the four DBP categories."""
    soup, seeds = BeautifulSoup(html, "lxml"), {}
    rx = {c: re.compile(re.escape(c), re.I) for c in CATEGORIES}
    for a in soup.find_all("a", href=True):
        txt = a.get_text(" ", strip=True)
        if len(txt) > 40 or a["href"].startswith(("#", "javascript", "mailto")):
            continue
        for c, r in rx.items():
            if r.search(txt) and len(txt) <= len(c) + 12:
                seeds.setdefault(urljoin(base, a["href"]), c)
    for sel in soup.find_all("select", attrs={"name": True}):
        form = sel.find_parent("form")
        action = urljoin(base, form.get("action") or base) if form else base
        for opt in sel.find_all("option"):
            txt, val = opt.get_text(" ", strip=True), opt.get("value")
            for c, r in rx.items():
                if val and r.fullmatch(txt):
                    u = urlparse(action)
                    q = dict(parse_qsl(u.query)); q[sel["name"]] = val
                    seeds.setdefault(urlunparse(u._replace(query=urlencode(q))), c)
    return seeds


class RawSink:
    def __init__(self, path):
        self.path, self.lock, self.seen = Path(path), asyncio.Lock(), set()
        if self.path.exists():
            for line in self.path.open(encoding="utf-8"):
                try:
                    d = json.loads(line)
                    self.seen.add(_rid(d["question"], d["answer"]))
                except Exception:
                    pass
        self.fh = self.path.open("a", encoding="utf-8")
        self.count = 0

    async def add(self, items, category, url):
        n = 0
        async with self.lock:
            for it in items:
                rid = _rid(it["question"], it["answer"])
                if rid in self.seen:
                    continue
                self.seen.add(rid)
                tag = it["tag"] if it["tag"] != "Umum" or not category else category
                self.fh.write(json.dumps({"question": it["question"], "answer": it["answer"],
                                          "tag": tag, "url": url}, ensure_ascii=False) + "\n")
                n += 1
            self.fh.flush()
            self.count += n
        return n


def _rid(q, a):
    return hashlib.sha1((q + "\x00" + a).encode()).hexdigest()


async def crawl_seed(seed, category, f, a, sink, bar):
    url, page_no, visited, empty = seed, a.start_page, set(), 0
    detail_re = re.compile(a.detail_pattern) if a.detail_pattern else None
    html = await f.get(url)
    while html and page_no < a.start_page + a.max_pages:
        visited.add(url)
        soup, items = parse_page(html)
        new = await sink.add(items, category, url)
        if detail_re:
            links = sorted({urljoin(url, l["href"]) for l in soup.find_all("a", href=True)
                            if detail_re.search(l["href"])} - visited)
            for dl, dh in zip(links, await asyncio.gather(*(f.get(l) for l in links))):
                visited.add(dl)
                if dh:
                    new += await sink.add(parse_page(dh)[1], category, dl)
        bar.update(1)
        bar.set_postfix(qa=sink.count, cat=category or "-")
        empty = empty + 1 if new == 0 else 0
        if empty >= 2:
            break
        nxt = next_url(soup, url, a.page_param, page_no)
        if not nxt or nxt in visited:
            break
        url, html, page_no = nxt, await f.get(nxt), page_no + 1


POSTBACK_RE = re.compile(r"__doPostBack\(\s*'([^']*)'\s*,\s*'([^']*)'\s*\)")


def form_data(soup):
    """All current form values (incl. __VIEWSTATE / __EVENTVALIDATION) for an ASP.NET postback."""
    data = {}
    for el in (soup.find("form") or soup).find_all(["input", "select", "textarea"]):
        name = el.get("name")
        if not name:
            continue
        if el.name == "input":
            t = (el.get("type") or "text").lower()
            if t in ("submit", "button", "image", "file", "reset"):
                continue
            if t in ("checkbox", "radio") and not el.has_attr("checked"):
                continue
            data[name] = el.get("value", "")
        elif el.name == "select":
            opt = el.find("option", selected=True) or el.find("option")
            data[name] = (opt.get("value") if opt and opt.has_attr("value") else opt.get_text(strip=True)) if opt else ""
        else:
            data[name] = el.get_text()
    return data


def pick_postback(soup, page):
    """Pager link to the page after `page`: 'Page$Next', else the smallest numbered link above it."""
    links = []
    for a in soup.find_all("a", href=True):
        m = POSTBACK_RE.search(a["href"])
        if m and m.group(2).startswith("Page$"):
            links.append((m.group(1), m.group(2)))
    for t, arg in links:
        if arg == "Page$Next":
            return t, arg
    nums = sorted((int(arg[5:]), t) for t, arg in links if arg[5:].isdigit() and int(arg[5:]) > page)
    return (nums[0][1], f"Page${nums[0][0]}") if nums else None


def pick_telerik_next(soup, page):
    """Telerik RadGrid pager: numbered <a> postbacks (empty argument) inside .rgNumPart; '...' = next window."""
    num = soup.select_one(".rgNumPart")
    if not num:
        return None
    links = [(l, POSTBACK_RE.search(l["href"])) for l in num.find_all("a", href=True)]
    links = [(l, m) for l, m in links if m]
    for l, m in links:
        if l.get_text(strip=True) == str(page + 1):
            return m.group(1), m.group(2)
    if links and links[-1][0].get_text(strip=True) in ("...", "\u2026"):
        return links[-1][1].group(1), links[-1][1].group(2)
    return None


def current_page(soup, fallback):
    cur = soup.select_one("a.rgCurrentPage span, span.rgCurrentPage")
    return int(cur.get_text(strip=True)) if cur and cur.get_text(strip=True).isdigit() else fallback


async def crawl_webforms(url, html, f, a, sink, bar):
    page, empty = 1, 0
    while html and page <= a.max_pages:
        soup, items = parse_page(html)
        await sink.add(items, None, url)
        bar.update(1)
        bar.set_postfix(qa=sink.count, page=page, rows=len(items))
        empty = empty + 1 if not items else 0
        if empty >= 2:
            log.warning("Two pages with no Q&A rows - stopping (check parser with `python3 scripts/datasets/scrape_dbp.py probe`).")
            break
        page = current_page(soup, page)
        nxt = pick_postback(soup, page) or pick_telerik_next(soup, page)
        if not nxt:
            log.info("Last page reached (%d).", page)
            return
        data = form_data(soup)
        data["__EVENTTARGET"], data["__EVENTARGUMENT"] = nxt
        html = await f.request("POST", url, data=data)
        page += 1
    if not html:
        log.warning("Page %d could not be fetched; re-run `crawl` later to continue (duplicates are skipped).", page)


async def run_crawl(a):
    f = AsyncFetcher(a.min_interval, a.retries, a.concurrency, not a.ignore_robots)
    sink = RawSink(a.raw)
    try:
        await f.init_robots(a.url)
        first = await f.get(a.url)
        if not first:
            sys.exit("Could not fetch the start page.")
        if "__VIEWSTATE" in first and POSTBACK_RE.search(htmllib.unescape(first)):
            log.info("ASP.NET WebForms grid detected -> postback pagination")
            with tqdm(unit="page", desc="Crawl") as bar:
                await crawl_webforms(a.url, first, f, a, sink, bar)
            log.info("Crawl done: %d unique Q&A in %s", sink.count, a.raw)
            return
        seeds = {s: c for s, c in (x.split("=", 1)[::-1] for x in a.seeds)} if a.seeds else discover_seeds(first, a.url)
        seeds.setdefault(a.url, None)
        log.info("Seeds: %s", {s: c for s, c in seeds.items()})
        with tqdm(unit="page", desc="Crawl") as bar:
            await asyncio.gather(*(crawl_seed(s, c, f, a, sink, bar) for s, c in seeds.items()))
        log.info("Crawl done: %d unique Q&A in %s", sink.count, a.raw)
    finally:
        sink.fh.close()
        await f.close()


# =============================================================== cleaning
URL_RE = re.compile(r"(https?://\S+|www\.\S+)", re.I)
EMAIL_RE = re.compile(r"\S+@\S+\.\S+")
TAG_RE = re.compile(r"<[^>]+>")
REF_URL_RE = re.compile(r"\b(lihat|rujuk|layari|klik|muat turun)\b[^.\n]*?(https?://|www\.)\S*[^.\n]*", re.I)
BOILER_RES = [re.compile(p, re.I) for p in (
    r"hak cipta", r"^©|©\s*(\d{4}|dewan)", r"copyright", r"^(kongsi|cetak|muat turun|share|print|kembali ke atas|back to top)\b",
    r"sila (klik|layari|hubungi)\b.*(pautan|laman|talian)", r"^laman \d+( daripada \d+)?$",
    r"^paparan \d+", r"^khidmat nasihat bahasa$", r"^portal rasmi", r"^(soalan|jawapan) (lain|berkaitan)\b",
)]
DOMAIN_RE = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:gov\.my|edu\.my|com\.my|org\.my|net\.my|my|com|org|net)\b", re.I)
BOILER_SENT_RE = re.compile(r"^(untuk (maklumat|rujukan) (lebih )?lanjut|sila (layari|hubungi|klik|rujuk (portal|laman|pautan)))\b", re.I)
BOILER_HINT_RE = re.compile(r"pautan|layari|laman|portal|www|\.my\b|\.com\b|hubungi|talian|e-?mel", re.I)
KEEP_CAPS = {"DBP", "SPM", "SJKC", "SJKT", "PPD", "JPN", "KPM", "UPSR", "PT3", "STPM", "DLP", "KSSR", "KBSR", "KBSM",
             "DSKP", "ICT", "PPG", "MBMMBI", "UKM", "IPG", "DBPKL", "PPKI", "SK", "SMK", "SJK"}
PROPER = {"melayu", "malaysia", "inggeris", "arab", "jawi", "cina", "tamil", "sabah", "sarawak", "indonesia", "brunei",
          "islam", "allah", "kuala", "lumpur", "johor", "kedah", "kelantan", "perak", "selangor", "pahang", "terengganu",
          "perlis", "melaka", "penang", "labuan", "putrajaya"}
MOJIBAKE_RE = re.compile(r"Ã.|Â.|â€|�")
TRUNC_RE = re.compile(r"(…|\.\.\.|[,:;(\-]|\b(dan|atau|yang|di|ke|dengan|untuk|serta)\b)\s*$", re.I)
QUOTES = str.maketrans({"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'",
                        "–": "-", "—": "-", "…": "...", " ": " "})


def drop_boiler_sentences(t):
    out = []
    for line in t.split("\n"):
        sents = re.split(r"(?<=[.!?])\s+", line)
        keep = [x for x in sents if not (BOILER_SENT_RE.match(x.strip()) and BOILER_HINT_RE.search(x))]
        out.append(" ".join(keep))
    return "\n".join(l for l in out if l.strip())


def fix_caps(text):
    """ALL-CAPS text (the portal stores questions in capitals) -> sentence case; known acronyms/digit tokens kept."""
    letters = [c for c in text if c.isalpha()]
    if not letters or sum(c.isupper() for c in letters) / len(letters) < 0.7:
        return text
    low = re.sub(r"[A-Za-z0-9]+", lambda m: m.group(0) if (m.group(0) in KEEP_CAPS or (any(c.isdigit() for c in m.group(0))
                 and m.group(0).isupper())) else m.group(0).lower(), text)
    low = re.sub(r"[a-z]+", lambda m: m.group(0).capitalize() if m.group(0) in PROPER else m.group(0), low)
    return re.sub(r"(^|[.?!:]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), low)


def clean_question(t):
    t = clean_text(t)
    t = re.sub(r"^soalan\b\s*[:.\-]?\s*", "", t, flags=re.I)     # leading label word
    return fix_caps(t)


def clean_text(t):
    t = htmllib.unescape(unicodedata.normalize("NFC", t))
    t = TAG_RE.sub(" ", t)
    t = REF_URL_RE.sub("", t)                              # "Lihat https://... untuk ..." -> drop whole phrase
    t = EMAIL_RE.sub("", URL_RE.sub("", t))
    t = drop_boiler_sentences(t)
    t = DOMAIN_RE.sub("", t)
    t = re.sub(r"\(\s*\)", "", t)
    lines = [ln.strip() for ln in t.splitlines()]
    t = "\n".join(ln for ln in lines if ln and not any(r.search(ln) for r in BOILER_RES))
    t = t.translate(QUOTES)
    t = re.sub(r"^(soalan|jawapan|pertanyaan)\s*[:\-]\s*", "", t, flags=re.I)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)                 # no space before punctuation
    t = re.sub(r"([,;:])(?=[^\s\d\"')\]])", r"\1 ", t)     # one space after , ; :
    t = re.sub(r"([!?,;:])\1+", r"\1", t)                  # '!!' '??' ',,'
    t = re.sub(r"(?<!\.)\.{2}(?!\.)", ".", t)              # '..' -> '.'
    t = re.sub(r"\.{4,}", "...", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def canon_tag(tag):
    for c in CATEGORIES:
        if c.lower() in (tag or "").lower():
            return c
    return (tag or "Umum").strip().title() or "Umum"


def bad_reason(q, ans, a):
    if len(q.split()) < a.min_question_words or len(q) < 10:
        return "question_short"
    if len(ans.split()) < a.min_answer_words:
        return "answer_short"
    if MOJIBAKE_RE.search(q + ans):
        return "corrupted"
    letters = sum(ch.isalpha() for ch in ans)
    if letters / max(1, len(ans)) < 0.55:
        return "corrupted"
    if TRUNC_RE.search(ans):
        return "truncated"
    return None


def embed(texts, model_name):
    try:
        from sentence_transformers import SentenceTransformer
        m = SentenceTransformer(model_name)
        return m.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=True), "dense"
    except Exception as e:
        log.warning("sentence-transformers/%s unavailable (%s) -> TF-IDF char-ngram fallback", model_name, type(e).__name__)
        from sklearn.feature_extraction.text import TfidfVectorizer
        return TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit_transform(texts), "tfidf"


def semantic_dedupe(recs, a):
    recs.sort(key=lambda r: -len(r["answer"].split()))          # keep the most complete answer
    E, kind = embed([r["question"] for r in recs], a.embed_model)
    thr = a.sim_threshold if kind == "dense" else a.tfidf_threshold
    n, removed = len(recs), np.zeros(len(recs), bool)
    for i in tqdm(range(n - 1), desc=f"Dedupe ({kind}, thr={thr})"):
        if removed[i]:
            continue
        s = E[i + 1:] @ E[i].T
        s = s.toarray().ravel() if kind == "tfidf" else s
        removed[i + 1:] |= s >= thr
    log.info("Semantic dedupe removed %d of %d", int(removed.sum()), n)
    return [r for r, rm in zip(recs, removed) if not rm]


def run_clean(a):
    stats, out, seen = {}, [], set()
    for line in Path(a.raw).open(encoding="utf-8"):
        d = json.loads(line)
        q, ans = clean_question(d["question"]), fix_caps(clean_text(d["answer"]))
        why = bad_reason(q, ans, a)
        if why:
            stats[why] = stats.get(why, 0) + 1
            continue
        key = re.sub(r"\W+", " ", q.lower()).strip()
        if key in seen:
            stats["exact_dup"] = stats.get("exact_dup", 0) + 1
            continue
        seen.add(key)
        out.append({"question": q, "answer": ans, "tag": canon_tag(d.get("tag"))})
    log.info("After rules: %d kept, dropped %s", len(out), stats)
    if not out:
        sys.exit("Nothing left after cleaning.")
    out = semantic_dedupe(out, a)
    with Path(a.clean).open("w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    tags = {}
    for r in out:
        tags[r["tag"]] = tags.get(r["tag"], 0) + 1
    log.info("Clean set: %d records -> %s | by category: %s", len(out), a.clean, tags)


# =============================================================== CoT augmentation
COT_SYSTEM = ("Anda ialah pakar linguistik Bahasa Melayu yang menyediakan data latihan untuk pembantu bahasa "
              "berautoriti DBP. Anda menulis penaakulan langkah demi langkah dalam Bahasa Melayu formal.")
COT_USER = """Kategori: {tag}
Soalan: {q}
Jawapan rasmi DBP: {a}

Tulis rantaian penaakulan 3 hingga 6 langkah bernombor (1., 2., 3. ...) yang membawa kepada jawapan rasmi di atas.

Peraturan wajib:
- Langkah 1: kenal pasti isu bahasa dalam soalan (ejaan, tatabahasa, istilah atau penggunaan kata).
- Langkah 2: nyatakan secara jelas kaedah atau peraturan yang berkaitan dengan menyebut nama sumbernya, iaitu "Tatabahasa Dewan" dan/atau "Kamus Dewan" (boleh ditambah "Pedoman Umum Ejaan Bahasa Melayu" atau "Pedoman Umum Pembentukan Istilah" jika sesuai).
- Sebut peraturan atau konsep sahaja. JANGAN reka nombor halaman, bab, perenggan atau petikan langsung.
- Penaakulan mesti selaras dengan jawapan rasmi. JANGAN tambah fakta yang bercanggah atau tidak disokong oleh jawapan rasmi.
- Langkah terakhir menyimpulkan perkara yang akan dinyatakan dalam jawapan, tanpa menyalin jawapan penuh.
- Jangan guna tag <think>, jangan tulis jawapan akhir selepas langkah, dan jangan sertakan URL.
Tulis langkah-langkah sahaja."""
LOCATOR_RE = re.compile(r"\b(halaman|muka surat|m\.s\.|ms\.)\s*\d+|\b(perenggan|bab|para\.?)\s*\d+", re.I)


def valid_cot(r):
    low, words = r.lower(), len(r.split())
    return (40 <= words <= 350
            and ("tatabahasa dewan" in low or "kamus dewan" in low)
            and not re.search(r"</?think>|https?://|www\.", low)
            and not LOCATOR_RE.search(r)
            and re.search(r"(^|\n)\s*1[.)]", r) is not None)


async def gen_cot(client, sem, a, rec):
    msgs = [{"role": "system", "content": COT_SYSTEM},
            {"role": "user", "content": COT_USER.format(tag=rec["tag"], q=rec["question"], a=rec["answer"])}]
    async with sem:
        for attempt in range(1, a.retries + 1):
            try:
                r = await client.post(f"{a.base_url.rstrip('/')}/chat/completions",
                                      json={"model": a.model, "messages": msgs, "max_tokens": 700,
                                            "temperature": min(0.3 + 0.2 * (attempt - 1), 0.8)},
                                      headers={"Authorization": f"Bearer {a.api_key}"})
                if r.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(min(30, 2 ** attempt + random.random()))
                    continue
                r.raise_for_status()
                text = r.json()["choices"][0]["message"]["content"].strip()
                text = re.sub(r"</?think>", "", text).strip()
                if valid_cot(text):
                    return text
            except (httpx.HTTPError, KeyError, ValueError):
                await asyncio.sleep(min(30, 2 ** attempt + random.random()))
    return None


def balanced_sample(recs, n):
    """Even share per category; small categories are taken whole and their unused share goes to the larger ones."""
    by = {}
    for r in recs:
        by.setdefault(r["tag"], []).append(r)
    out, left = [], n
    for i, c in enumerate(sorted(by, key=lambda c: len(by[c]))):
        take = by[c][: left // (len(by) - i)]
        out += take
        left -= len(take)
    random.shuffle(out)
    return out


async def run_cot(a):
    recs = [json.loads(l) for l in Path(a.clean).open(encoding="utf-8")]
    cache = Path(a.cot_cache)
    done = {}
    if cache.exists():
        for l in cache.open(encoding="utf-8"):
            d = json.loads(l)
            done[d["id"]] = d["reasoning"]
    todo = [r for r in recs if _rid(r["question"], r["answer"]) not in done]
    if a.categories:
        keep = {c.lower() for c in a.categories}
        todo = [r for r in todo if r["tag"].lower() in keep]
    if a.limit:                                   # random (not longest-first) subset
        random.Random(a.seed).shuffle(todo)
        todo = balanced_sample(todo, a.limit) if a.balance else todo[:a.limit]
    log.info("CoT categories to generate: %s", {c: sum(r["tag"] == c for r in todo) for c in sorted({r["tag"] for r in todo})})
    log.info("CoT: %d cached, %d to generate", len(done), len(todo))
    sem = asyncio.Semaphore(a.llm_concurrency)
    ok = bad = 0
    async with httpx.AsyncClient(timeout=a.timeout) as client:
        with cache.open("a", encoding="utf-8") as fh, Path(a.cot_cache + ".rejected").open("a", encoding="utf-8") as rj:
            async def one(rec):
                return rec, await gen_cot(client, sem, a, rec)
            bar = tqdm(total=len(todo), desc="CoT", unit="qa")
            for fut in asyncio.as_completed([one(r) for r in todo]):
                rec, text = await fut
                if text:
                    fh.write(json.dumps({"id": _rid(rec["question"], rec["answer"]), "reasoning": text},
                                        ensure_ascii=False) + "\n")
                    fh.flush(); ok += 1
                else:
                    rj.write(json.dumps({"question": rec["question"]}, ensure_ascii=False) + "\n")
                    bad += 1
                bar.update(1); bar.set_postfix(ok=ok, rejected=bad)
            bar.close()
    log.info("CoT done: %d ok, %d rejected after retries", ok, bad)


# =============================================================== build / audit
def load_final(a):
    cot = {}
    for l in Path(a.cot_cache).open(encoding="utf-8"):
        d = json.loads(l)
        cot[d["id"]] = d["reasoning"]
    out = []
    for l in Path(a.clean).open(encoding="utf-8"):
        r = json.loads(l)
        rid = _rid(r["question"], r["answer"])
        if rid in cot:
            out.append({"messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": r["question"]},
                {"role": "assistant", "content": f"<think>\n{cot[rid]}\n</think>\n{r['answer']}"}]})
    return out


def run_build(a):
    out = load_final(a)
    random.Random(a.seed).shuffle(out)
    if a.target and len(out) > a.target:
        out = out[:a.target]
    with Path(a.out).open("w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    msg = f"Wrote {len(out)} examples -> {a.out}"
    if a.target and len(out) < a.target:
        msg += f"  (below target {a.target}: the portal/filters yielded fewer valid pairs)"
    log.info(msg)


def run_audit(a):
    out = load_final(a)
    for r in random.Random(a.seed).sample(out, min(a.n, len(out))):
        m = r["messages"]
        print("=" * 78, f"\nQ: {m[1]['content']}\n\n{m[2]['content']}\n")


# =============================================================== CLI
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["crawl", "clean", "cot", "build", "all", "audit"])
    g = p.add_argument
    g("--url", default=START_URL); g("--seeds", nargs="*", help="override discovery: Category=URL ...")
    g("--raw", default="datasets/scraped/raw_dbp.jsonl"); g("--clean", default="datasets/scraped/clean_dbp.jsonl")
    g("--cot-cache", default="datasets/scraped/cot_cache.jsonl"); g("--out", default="datasets/training/dbp_high_quality_5k.jsonl")
    g("--max-pages", type=int, default=2000); g("--start-page", type=int, default=1)
    g("--page-param"); g("--detail-pattern")
    g("--concurrency", type=int, default=4); g("--min-interval", type=float, default=1.5)
    g("--retries", type=int, default=5); g("--ignore-robots", action="store_true")
    g("--min-answer-words", type=int, default=15); g("--min-question-words", type=int, default=3)
    g("--embed-model", default="BAAI/bge-m3")
    g("--sim-threshold", type=float, default=0.92, help="dense cosine above which questions are duplicates")
    g("--tfidf-threshold", type=float, default=0.70, help="same, for the TF-IDF fallback")
    g("--base-url", default="http://localhost:8091/v1"); g("--model", default="qwen2.5-32b-instruct")
    g("--api-key", default="none"); g("--llm-concurrency", type=int, default=32)
    g("--timeout", type=float, default=180); g("--limit", type=int, default=0)
    g("--categories", nargs="*", help="only generate CoT for these categories, e.g. Tatabahasa Ejaan Istilah Makna")
    g("--balance", action="store_true", help="with --limit: equal number per category instead of proportional")
    g("--target", type=int, default=5000); g("--seed", type=int, default=42); g("--n", type=int, default=5)
    a = p.parse_args()
    for q in (a.raw, a.clean, a.cot_cache, a.out):
        Path(q).parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        if a.command in ("crawl", "all"):
            asyncio.run(run_crawl(a))
        if a.command in ("clean", "all"):
            run_clean(a)
        if a.command in ("cot", "all"):
            asyncio.run(run_cot(a))
        if a.command in ("build", "all"):
            run_build(a)
        if a.command == "audit":
            run_audit(a)
    except KeyboardInterrupt:
        log.info("Interrupted: progress is saved, re-run to resume.")


if __name__ == "__main__":
    main()
