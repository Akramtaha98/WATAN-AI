#!/usr/bin/env python3
"""
malay_rag_pipeline.py  -  WaRiSAN Melayu data-processing pipeline (Malay RAG corpus builder)

Four sequential stages -> one clean data.jsonl (one JSON object per chunk):

  1. COLLECT    Malay Wikipedia (MediaWiki API) | RSS news feeds | custom BeautifulSoup site specs
                | local files.  Async (httpx), robots.txt-aware, polite per-host rate limiting,
                retries with backoff.
  2. FILTER     HTML/ads/nav/URL stripping  ->  Malay language gate (lexicon scorer, optional
                langdetect; separates Malay from Indonesian and from English code-switching)
                ->  exact + MinHash-LSH near-duplicate removal.
  3. NORMALISE  informal -> baku Malay (protected: quotations, linguistic codes such as K.Penerang /
                RSAFK1 / {..} formulas, numbers), punctuation + spacing clean-up.
  4. CHUNK      sentence-aligned passages of 300-400 tokens with ~50-token overlap, annotated with
                source URL, title, publication date, domain category and a 0-1 quality score.

Quick start
-----------
    pip install httpx beautifulsoup4 lxml feedparser datasketch          # core
    pip install langdetect transformers                                  # optional extras
    python malay_rag_pipeline.py --out data.jsonl --wiki-limit 200 \
        --tokenizer BAAI/bge-m3 --report report.json

    # your own site specs / feeds / lexicon (see pipeline_config.example.json)
    python malay_rag_pipeline.py --config pipeline_config.json --out data.jsonl

    # process local .txt/.md/.html files only (no network)
    python malay_rag_pipeline.py --offline-dir ./my_texts --no-default-feeds --wiki-limit 0

Compliance defaults (change deliberately, not casually)
--------------------------------------------------------
* robots.txt is always honoured (per URL, per host, with Crawl-delay).
* A site whose robots.txt disallows known AI-training crawlers (GPTBot, CCBot, ClaudeBot,
  Google-Extended, ...) is treated as an AI-training opt-out and SKIPPED
  (override: --ignore-ai-optout, only if you have the publisher's permission).
* Wikipedia text is CC BY-SA: source URL + title are kept in every chunk's metadata for attribution.
* News articles are copyrighted: use them according to the publisher's terms / your institution's policy.
"""
from __future__ import annotations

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
from abc import ABC, abstractmethod
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator, Iterable, Optional
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

log = logging.getLogger("warisan.pipeline")

# =============================================================================================
# Configuration
# =============================================================================================
AI_CRAWLERS = {"gptbot", "chatgpt-user", "ccbot", "claudebot", "claude-web", "anthropic-ai",
               "google-extended", "perplexitybot", "bytespider", "omgilibot", "cohere-ai"}

DEFAULT_FEEDS = [
    {"name": "utusan", "url": "https://www.utusan.com.my/feed/", "category": ""},
    {"name": "kosmo", "url": "https://www.kosmo.com.my/feed/", "category": ""},
    # Bernama's robots.txt opts out of AI crawlers -> skipped automatically unless --ignore-ai-optout
    {"name": "bernama", "url": "https://www.bernama.com/bm/rssfeed.php", "category": ""},
]
DEFAULT_WIKI_CATEGORIES = ["Bahasa Melayu", "Linguistik", "Sastera Melayu"]


@dataclass
class Config:
    out: str = "data.jsonl"
    report: str = "pipeline_report.json"
    rejected: str = ""                      # path for rejected.jsonl (reason per doc), "" = off
    user_agent: str = "WarisanResearchBot/0.1 (UKM WaRiSAN Melayu research; contact: set-your-email@ukm.edu.my)"
    timeout: float = 30.0
    concurrency: int = 6
    delay: float = 1.0                      # min seconds between requests to the same host
    retries: int = 3
    ignore_ai_optout: bool = False
    # sources
    wiki_api: str = "https://ms.wikipedia.org/w/api.php"
    wiki_categories: list = field(default_factory=lambda: list(DEFAULT_WIKI_CATEGORIES))
    wiki_depth: int = 1
    wiki_limit: int = 100                   # max pages from categories (0 = skip Wikipedia)
    wiki_random: int = 0                    # extra random articles
    feeds: list = field(default_factory=lambda: [dict(f) for f in DEFAULT_FEEDS])
    feed_fetch_full: bool = True            # fetch the article page when the feed only has a teaser
    sites: list = field(default_factory=list)   # custom CSS-selector site specs (see SiteSpec)
    offline_dir: str = ""
    max_docs: int = 0                       # 0 = unlimited
    # filtering
    min_words: int = 80                     # minimum words per cleaned document
    min_malay_para_ratio: float = 0.7       # share of paragraphs that must be Malay
    max_english_ratio: float = 0.10
    lsh_threshold: float = 0.80
    lsh_perm: int = 128
    # normalisation
    lexicon: str = ""                       # optional JSON {"informal": "baku"} merged into the built-in map
    # chunking
    tokenizer: str = ""                     # HF tokenizer id (e.g. BAAI/bge-m3); "" = regex approximation
    chunk_min: int = 300
    chunk_max: int = 400
    chunk_overlap: int = 50
    min_quality: float = 0.50

    @classmethod
    def from_file(cls, path: str) -> "Config":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        cfg = cls()
        for k, v in data.items():
            if not hasattr(cfg, k):
                raise SystemExit(f"Unknown config key: {k}")
            setattr(cfg, k, v)
        return cfg


@dataclass
class RawDoc:
    url: str
    title: str
    text: str                       # paragraphs separated by blank lines; headings as '## Title'
    published: str = ""             # ISO date (YYYY-MM-DD) when known
    source_type: str = ""           # wikipedia | rss | web | local
    source_name: str = ""
    category_hint: str = ""
    noise_ratio: float = 0.0        # filled by the cleaner
    quality: float = 0.0            # filled by the scorer
    lang_info: dict = field(default_factory=dict)
    informal_hits: int = 0


# =============================================================================================
# HTTP layer: robots.txt, politeness, retries
# =============================================================================================
@dataclass
class SimpleResponse:
    """Minimal httpx.Response look-alike returned by the urllib fallback."""
    status_code: int
    content: bytes
    encoding: str = "utf-8"

    @property
    def text(self) -> str:
        return self.content.decode(self.encoding, errors="replace")

    def json(self):
        return json.loads(self.content)


def _urllib_get(url: str, params: Optional[dict], ua: str, timeout: float) -> Optional[SimpleResponse]:
    """Some CDNs/WAFs reject httpx's request fingerprint but accept the stdlib client with the same polite UA."""
    import urllib.error
    import urllib.parse
    import urllib.request
    full = url + (("&" if "?" in url else "?") + urllib.parse.urlencode(params)) if params else url
    req = urllib.request.Request(full, headers={"User-Agent": ua, "Accept-Language": "ms,en;q=0.5"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return SimpleResponse(r.status, r.read())
    except urllib.error.HTTPError as e:
        return SimpleResponse(e.code, e.read() or b"")
    except Exception:
        return None


class Fetcher:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.client = httpx.AsyncClient(
            headers={"User-Agent": cfg.user_agent, "Accept-Language": "ms,en;q=0.5"},
            timeout=cfg.timeout, follow_redirects=True)
        self._sem = asyncio.Semaphore(cfg.concurrency)
        self._host_lock: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, tuple[Optional[robotparser.RobotFileParser], bool, float]] = {}

    async def aclose(self) -> None:
        await self.client.aclose()

    # ---- robots -----------------------------------------------------------------------
    async def _load_robots(self, base: str):
        if base in self._robots:
            return self._robots[base]
        rp, optout, crawl_delay = None, False, 0.0
        try:
            r = await self.client.get(base + "/robots.txt")
            if r.status_code == 403:
                r = await asyncio.to_thread(_urllib_get, base + "/robots.txt", None, self.cfg.user_agent, self.cfg.timeout) or r
            if r.status_code == 200 and "<html" not in r.text[:200].lower():
                rp = robotparser.RobotFileParser()
                rp.parse(r.text.splitlines())
                optout = self._detects_ai_optout(r.text)
                crawl_delay = float(rp.crawl_delay(self.cfg.user_agent) or rp.crawl_delay("*") or 0)
        except Exception as e:           # robots unreachable -> allow (standard practice), but log
            log.debug("robots.txt unreachable for %s: %s", base, e)
        self._robots[base] = (rp, optout, crawl_delay)
        return self._robots[base]

    @staticmethod
    def _detects_ai_optout(text: str) -> bool:
        """True if any known AI-training crawler group contains 'Disallow: /'."""
        group_agents: list[str] = []
        in_rules = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            field_, value = [x.strip() for x in line.split(":", 1)]
            field_ = field_.lower()
            if field_ == "user-agent":
                if in_rules:
                    group_agents, in_rules = [], False
                group_agents.append(value.lower())
            else:
                in_rules = True
                if field_ == "disallow" and value == "/" and any(a in AI_CRAWLERS for a in group_agents):
                    return True
        return False

    async def allowed(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        rp, optout, _ = await self._load_robots(base)
        if optout and not self.cfg.ignore_ai_optout:
            log.warning("SKIP %s: robots.txt opts out of AI-training crawlers (use --ignore-ai-optout only with permission)", p.netloc)
            return False
        if rp is None:
            return True
        return rp.can_fetch(self.cfg.user_agent, url) or rp.can_fetch("*", url)

    # ---- GET --------------------------------------------------------------------------
    async def get(self, url: str, *, params: Optional[dict] = None, check_robots: bool = True,
                  allow_error_body: bool = False) -> Optional[httpx.Response]:
        if check_robots and not await self.allowed(url):
            return None
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        _, _, crawl_delay = await self._load_robots(base)
        wait = max(self.cfg.delay, crawl_delay)
        last_err = None
        for attempt in range(1, self.cfg.retries + 1):
            async with self._sem:
                async with self._host_lock[p.netloc]:
                    gap = time.monotonic() - self._last_hit.get(p.netloc, 0.0)
                    if gap < wait:
                        await asyncio.sleep(wait - gap)
                    self._last_hit[p.netloc] = time.monotonic()
                try:
                    r = await self.client.get(url, params=params)
                    if r.status_code == 403:
                        fb = await asyncio.to_thread(_urllib_get, url, params, self.cfg.user_agent, self.cfg.timeout)
                        if fb is not None and fb.status_code == 200:
                            return fb
                    if r.status_code == 200 or (allow_error_body and r.content):
                        return r
                    if r.status_code in (429, 500, 502, 503, 504):
                        last_err = f"HTTP {r.status_code}"
                    else:
                        log.warning("GET %s -> HTTP %s", url, r.status_code)
                        return None
                except (httpx.TransportError, httpx.TimeoutException) as e:
                    last_err = repr(e)
            await asyncio.sleep(min(30, 2 ** attempt + random.random()))
        log.warning("GET failed after %d tries: %s (%s)", self.cfg.retries, url, last_err)
        return None


# =============================================================================================
# Stage 1 - collectors
# =============================================================================================
class Collector(ABC):
    name = "collector"

    @abstractmethod
    def collect(self, fx: Fetcher) -> AsyncIterator[RawDoc]:
        ...


NOISE_CLASS_RE = re.compile(
    r"(^|[-_ ])(ad|ads|advert\w*|banner|promo\w*|sponsor\w*|share|social|related|comment\w*|subscribe|newsletter|"
    r"cookie|popup|modal|sidebar|widget|breadcrumb\w*|pagination|tags?|menu|nav\w*|footer|header|toolbar|"
    r"outbrain|taboola|disqus|author-box|read-?more|baca-?juga)([-_ ]|$)", re.I)
DROP_TAGS = ["script", "style", "noscript", "iframe", "svg", "form", "button", "nav", "footer", "header",
             "aside", "figure", "figcaption", "select", "input", "template", "canvas", "video", "audio"]


def html_to_text(markup: str, *, body_selector: str = "", remove_selectors: Iterable[str] = ()) -> str:
    """HTML -> paragraphs (blank-line separated). Headings are emitted as '## Heading'."""
    soup = BeautifulSoup(markup, "lxml")
    for sel in remove_selectors:
        for el in soup.select(sel):
            el.decompose()
    for el in soup(DROP_TAGS):
        el.decompose()
    scope = soup.select_one(body_selector) if body_selector else None
    for el in (scope or soup).find_all(True):      # with a body selector, only noise INSIDE the body is stripped
        if el.attrs is None:          # already detached
            continue
        ident = " ".join(filter(None, [" ".join(el.get("class", []) or []), el.get("id") or ""]))
        if ident and NOISE_CLASS_RE.search(ident) and el.name not in ("html", "body", "article", "main"):
            el.decompose()
    def extract(root) -> str:
        out: list[str] = []
        for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "blockquote"]):
            t = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
            if not t:
                continue
            if el.name in ("h1", "h2", "h3", "h4"):
                out.append("## " + t)
            elif el.name == "li" and len(t.split()) < 6:
                continue                        # menu-like list items
            else:
                out.append(t)
        return "\n\n".join(out)

    roots = []
    if scope is not None:
        roots.append(scope)
    roots += [soup.find("article"), soup.find("main"), soup.body, soup]
    best = ""
    for root in filter(None, roots):
        txt = extract(root)
        if len(txt.split()) >= 80:             # a wrapper that holds only the headline/lede is not the article body
            return txt
        if len(txt.split()) > len(best.split()):
            best = txt
    return best


class WikipediaCollector(Collector):
    """Malay Wikipedia via the MediaWiki API (same endpoints mwclient wraps; no extra dependency)."""
    name = "wikipedia"

    def __init__(self, cfg: Config):
        self.cfg = cfg

    async def _api(self, fx: Fetcher, **params) -> dict:
        params.update(format="json", formatversion=2)
        r = await fx.get(self.cfg.wiki_api, params=params, check_robots=False)
        return r.json() if r else {}

    async def _category_pages(self, fx: Fetcher, cat: str, depth: int, limit: int) -> list[tuple[str, str]]:
        """BFS over a category tree -> [(title, category)]."""
        seen_cats, pages = set(), []
        queue = [(("Kategori:" + cat) if not cat.lower().startswith("kategori:") else cat, 0)]
        while queue and len(pages) < limit:
            title, d = queue.pop(0)
            if title in seen_cats:
                continue
            seen_cats.add(title)
            cont: dict = {}
            while len(pages) < limit:
                data = await self._api(fx, action="query", list="categorymembers", cmtitle=title,
                                       cmlimit=500, cmtype="page|subcat", **cont)
                for m in data.get("query", {}).get("categorymembers", []):
                    if m["ns"] == 0:
                        pages.append((m["title"], cat))
                    elif m["ns"] == 14 and d < self.cfg.wiki_depth:
                        queue.append((m["title"], d + 1))
                if "continue" in data:
                    cont = data["continue"]
                else:
                    break
        return pages[:limit]

    async def _extracts(self, fx: Fetcher, titles: list[str], cat: str) -> list[RawDoc]:
        data = await self._api(fx, action="query", prop="extracts|revisions|info", explaintext=1,
                               exsectionformat="wiki", exlimit="max", rvprop="timestamp",
                               inprop="url", redirects=1, titles="|".join(titles))
        docs = []
        for pg in data.get("query", {}).get("pages", []):
            text = pg.get("extract") or ""
            if not text or pg.get("missing"):
                continue
            ts = (pg.get("revisions") or [{}])[0].get("timestamp", "")[:10]
            docs.append(RawDoc(url=pg.get("fullurl") or f"https://ms.wikipedia.org/?curid={pg.get('pageid')}",
                               title=pg.get("title", ""), text=text, published=ts,
                               source_type="wikipedia", source_name="ms.wikipedia.org", category_hint=cat))
        return docs

    async def collect(self, fx: Fetcher) -> AsyncIterator[RawDoc]:
        if self.cfg.wiki_limit <= 0 and self.cfg.wiki_random <= 0:
            return
        todo: list[tuple[str, str]] = []
        per_cat = max(1, self.cfg.wiki_limit // max(1, len(self.cfg.wiki_categories))) if self.cfg.wiki_limit else 0
        for cat in self.cfg.wiki_categories if per_cat else []:
            try:
                todo += await self._category_pages(fx, cat, self.cfg.wiki_depth, per_cat)
            except Exception as e:
                log.warning("wikipedia category %r failed: %s", cat, e)
        if self.cfg.wiki_random:
            data = await self._api(fx, action="query", list="random", rnnamespace=0,
                                   rnlimit=min(500, self.cfg.wiki_random))
            todo += [(m["title"], "") for m in data.get("query", {}).get("random", [])]
        seen = set()
        todo = [(t, c) for t, c in todo if not (t in seen or seen.add(t))]
        log.info("wikipedia: %d pages to fetch", len(todo))
        # full-text extracts are limited to ONE page per request -> fetch individually
        for title, cat in todo:
            try:
                docs = await self._extracts(fx, [title], cat)
            except Exception as e:
                log.warning("wikipedia %r failed: %s", title, e)
                continue
            for doc in docs:
                yield doc


class RSSCollector(Collector):
    name = "rss"
    DATELINE_TITLE_RE = re.compile(r"^([A-Za-zÀ-ÿ &/]{2,25}?)\s:\s(.+)$")      # Bernama: "Sukan : Tajuk"

    def __init__(self, cfg: Config):
        self.cfg = cfg

    async def collect(self, fx: Fetcher) -> AsyncIterator[RawDoc]:
        import feedparser
        for feed in self.cfg.feeds:
            if not await fx.allowed(feed["url"]):
                continue
            r = await fx.get(feed["url"], allow_error_body=True)
            if r is None:
                continue
            parsed = feedparser.parse(r.content)
            log.info("rss %-10s %d entries", feed.get("name", feed["url"]), len(parsed.entries))
            for e in parsed.entries:
                link, title = e.get("link", ""), e.get("title", "").strip()
                cat = feed.get("category", "")
                m = self.DATELINE_TITLE_RE.match(title)
                if m:
                    cat, title = cat or m.group(1), m.group(2)
                if not cat and e.get("tags"):
                    cat = e.tags[0].get("term", "")
                body_html = (e.get("content") or [{}])[0].get("value") or e.get("summary", "")
                text = html_to_text(body_html)
                if self.cfg.feed_fetch_full and len(text.split()) < 120 and link:
                    page = await fx.get(link)
                    if page is not None:
                        full = html_to_text(page.text)
                        if len(full.split()) > len(text.split()):
                            text = full
                pub = ""
                if e.get("published_parsed"):
                    pub = datetime(*e.published_parsed[:6], tzinfo=timezone.utc).strftime("%Y-%m-%d")
                yield RawDoc(url=link, title=title, text=text, published=pub, source_type="rss",
                             source_name=feed.get("name", urlparse(feed["url"]).netloc), category_hint=cat)


@dataclass
class SiteSpec:
    """Selector-driven description of a site (JSON-configurable). Subclass SiteParser for odd layouts."""
    name: str
    urls: list = field(default_factory=list)
    index_url: str = ""                 # page listing article links ...
    link_selector: str = ""             # ... CSS selector for the <a> elements on it
    max_links: int = 50
    title_selector: str = "h1"
    body_selector: str = "article"
    date_selector: str = ""             # e.g. "time"; reads 'datetime' attr if present, else text
    remove_selectors: list = field(default_factory=list)
    category: str = ""


class SiteParser:
    """Default parser: CSS selectors from a SiteSpec. Override parse() for custom structure."""

    def __init__(self, spec: SiteSpec):
        self.spec = spec

    def parse(self, markup: str, url: str) -> Optional[RawDoc]:
        s = self.spec
        soup = BeautifulSoup(markup, "lxml")
        t_el = soup.select_one(s.title_selector) if s.title_selector else None
        title = t_el.get_text(" ", strip=True) if t_el else (soup.title.get_text(strip=True) if soup.title else "")
        date = ""
        if s.date_selector:
            d_el = soup.select_one(s.date_selector)
            if d_el:
                raw = d_el.get("datetime") or d_el.get_text(" ", strip=True)
                m = re.search(r"\d{4}-\d{2}-\d{2}", raw)
                date = m.group(0) if m else raw[:30]
        text = html_to_text(markup, body_selector=s.body_selector, remove_selectors=s.remove_selectors)
        return RawDoc(url=url, title=title, text=text, published=date, source_type="web",
                      source_name=s.name, category_hint=s.category) if text else None


class HTMLSiteCollector(Collector):
    name = "web"

    def __init__(self, cfg: Config, parser_cls: type = SiteParser):
        self.cfg, self.parser_cls = cfg, parser_cls

    async def collect(self, fx: Fetcher) -> AsyncIterator[RawDoc]:
        for raw in self.cfg.sites:
            spec = SiteSpec(**raw)
            parser = self.parser_cls(spec)
            urls = list(spec.urls)
            if spec.index_url and spec.link_selector:
                idx = await fx.get(spec.index_url)
                if idx is not None:
                    soup = BeautifulSoup(idx.text, "lxml")
                    for a in soup.select(spec.link_selector)[: spec.max_links]:
                        if a.get("href"):
                            urls.append(urljoin(spec.index_url, a["href"]))
            urls = list(dict.fromkeys(urls))
            log.info("web %-10s %d urls", spec.name, len(urls))
            for u in urls:
                r = await fx.get(u)
                if r is None:
                    continue
                try:
                    doc = parser.parse(r.text, u)
                except Exception as e:
                    log.warning("parse failed %s: %s", u, e)
                    continue
                if doc:
                    yield doc


class LocalFileCollector(Collector):
    """*.txt / *.md / *.html files from a folder (e.g. your own DBP excerpts). No network."""
    name = "local"

    def __init__(self, folder: str):
        self.folder = Path(folder)

    async def collect(self, fx: Fetcher) -> AsyncIterator[RawDoc]:
        for p in sorted(self.folder.rglob("*")):
            if p.suffix.lower() not in (".txt", ".md", ".html", ".htm"):
                continue
            raw = p.read_text(encoding="utf-8", errors="ignore")
            text = html_to_text(raw) if p.suffix.lower() in (".html", ".htm") else raw
            yield RawDoc(url=p.resolve().as_uri(), title=p.stem.replace("_", " "), text=text,
                         published=datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d"),
                         source_type="local", source_name=self.folder.name)


async def collect_all(cfg: Config) -> list[RawDoc]:
    fx = Fetcher(cfg)
    collectors: list[Collector] = []
    if cfg.wiki_limit > 0 or cfg.wiki_random > 0:
        collectors.append(WikipediaCollector(cfg))
    if cfg.feeds:
        collectors.append(RSSCollector(cfg))
    if cfg.sites:
        collectors.append(HTMLSiteCollector(cfg))
    if cfg.offline_dir:
        collectors.append(LocalFileCollector(cfg.offline_dir))

    docs: list[RawDoc] = []

    async def run(c: Collector):
        n = 0
        try:
            async for d in c.collect(fx):
                docs.append(d)
                n += 1
                if cfg.max_docs and len(docs) >= cfg.max_docs:
                    break
        except Exception:
            log.exception("collector %s crashed (continuing with the others)", c.name)
        log.info("collector %-10s -> %d docs", c.name, n)

    try:
        await asyncio.gather(*(run(c) for c in collectors))
    finally:
        await fx.aclose()
    return docs[: cfg.max_docs] if cfg.max_docs else docs


# =============================================================================================
# Stage 2a - noise reduction
# =============================================================================================
URL_RE = re.compile(r"(?:https?://|ftp://|www\.)\S+", re.I)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff\u00ad]")
CITE_RE = re.compile(r"\[(?:\d{1,3}|sunting|perlu rujukan|rujukan diperlukan|petikan diperlukan|butuh rujukan)\]", re.I)
WIKI_HEADING_RE = re.compile(r"^\s*(={2,6})\s*(.+?)\s*\1\s*$")
WIKI_TAIL_SECTIONS = {"rujukan", "pautan luar", "lihat juga", "nota", "nota kaki", "bibliografi", "bacaan lanjut",
                      "galeri", "sumber", "catatan", "pranala luar", "pautan", "senarai rujukan", "rujukan umum"}
BOILERPLATE_RE = re.compile(
    r"^(the post .{0,200}appeared first on|baca juga|baca lagi|turut dibaca|ikuti kami|ikuti (?:kami|saluran)|sertai (?:saluran|kami)|"
    r"muat turun aplikasi|langgan|layari|klik (?:di sini|untuk)|hak cipta|hakcipta|©|copyright|"
    r"semua hak terpelihara|iklan|advertisement|sponsored|kongsi|share|tweet|facebook|twitter|instagram|"
    r"whatsapp|telegram|tiktok|youtube|komen|komen anda|related|artikel berkaitan|berita berkaitan|"
    r"terkini|trending|tag|tags|topik|sumber|foto|gambar|video|ikuti|follow|subscribe|log masuk|daftar)\b.{0,80}$",
    re.I)
DATELINE_RE = re.compile(
    r"^\s*(?:[A-ZÀ-Ý][A-ZÀ-Ý .'/-]{2,40},\s*\d{1,2}\s+\w{3,9}\s*(?:\((?:Bernama|AWANI|Utusan|BH|Kosmo)[^)]*\))?\s*[-–—]{1,2}\s*"
    r"|[A-ZÀ-Ý][A-ZÀ-Ý .'/-]{2,40}:\s+)")                     # 'KUALA LUMPUR: ...' (Utusan/Kosmo style)
AGENCY_TAIL_RE = re.compile(r"\s*[-–—]{1,2}\s*(?:BERNAMA|AWANI|UTUSAN|KOSMO!?|BH ONLINE)\s*$", re.I)
NAV_SEP_RE = re.compile(r"[|»›•·▪►|]")


def clean_document(raw: str) -> tuple[str, float]:
    """Strip noise from a RawDoc text. Returns (clean_text, noise_ratio)."""
    raw0 = raw
    text = htmllib.unescape(unicodedata.normalize("NFC", raw))
    text = ZERO_WIDTH_RE.sub("", text).replace("\u00a0", " ").replace("\r", "")
    text = URL_RE.sub(" ", text)
    text = EMAIL_RE.sub(" ", text)
    text = CITE_RE.sub("", text)
    out: list[str] = []
    seen: set[str] = set()
    for line in re.split(r"\n+", text):
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            continue
        m = WIKI_HEADING_RE.match(line)
        if m:
            head = m.group(2).strip()
            if head.lower() in WIKI_TAIL_SECTIONS:
                break                              # everything after is references / external links
            line = "## " + head
        elif line.startswith("## "):
            head = line[3:].strip()
            if head.lower() in WIKI_TAIL_SECTIONS:
                break
        if line.startswith("## "):
            out.append(line)
            continue
        if BOILERPLATE_RE.match(line) and len(line.split()) < 14:
            continue
        if len(NAV_SEP_RE.findall(line)) >= 3 and len(line.split()) < 40:
            continue                                # menu / breadcrumb / tag cloud
        if line.isupper() and len(line.split()) < 6:
            continue                                # ALL-CAPS nav labels
        line = DATELINE_RE.sub("", line)
        line = AGENCY_TAIL_RE.sub("", line).strip()
        if len(line.split()) < 5 or len(re.findall(r"[A-Za-zÀ-ÿ]", line)) < 0.5 * len(line):
            continue                                # fragments, table debris, numeric lines
        key = line.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(line)
    # drop headings that lost their body
    cleaned: list[str] = []
    for i, ln in enumerate(out):
        if ln.startswith("## ") and (i + 1 == len(out) or out[i + 1].startswith("## ")):
            continue
        cleaned.append(ln)
    result = "\n\n".join(cleaned)
    noise = 1.0 - (len(result) / max(1, len(raw0)))
    return result, max(0.0, min(1.0, noise))


# =============================================================================================
# Stage 2b - language gate (Malay vs Indonesian vs English / code-switching)
# =============================================================================================
# Words that are strongly Malay-Malaysia, strongly Indonesian, or English function words.
MALAY_MARKERS = set("""yang dan di ke dari untuk dengan pada dalam itu ini atau juga serta oleh kepada telah akan
 sedang masih tidak bukan belum sudah lebih amat sangat antara terhadap bagi kata katanya berkata menurut mengikut
 seorang beberapa semua setiap manakala tetapi namun apabila jika sekiranya kerana supaya agar sebelum selepas semasa
 pihak kerajaan negara rakyat ialah adalah boleh perlu mesti hendak mahu bahawa sahaja pula lagi hanya turut
 antaranya berikutan susulan sebanyak kira-kira semalam hari ini esok lalu kini""".split())
# Evidence of *Malaysian* Malay vs *Indonesian* (only words that are clearly one or the other).
MALAY_ONLY = set("""sahaja kerana daripada bahawa ramai semasa kenyataan manakala sekiranya apabila selepas
 pihak berkenaan jabatan majlis menerusi susulan berikutan kira-kira ialah hendak mahu""".split())
INDO_ONLY = set("""bahwa karena bisa pemerintah perusahaan kepolisian gubernur dimana kantor nggak gak enggak banget
 aja dong kebutuhan sehingga-nya yg kalau-saja dikarenakan""".split())
EN_FUNCTION = set("""the of and to in is are was were be been that this with for as on by at from or an it its
 not have has had which who will would can could their they we you he she his her our your but if than then
 about into over after before also more most other some such only new one two""".split())
WORD_RE = re.compile(r"[A-Za-zÀ-ÿ']+")


def lexicon_scores(text: str) -> dict:
    toks = [w.lower().strip("'") for w in WORD_RE.findall(text)]
    n = max(1, len(toks))
    ms = sum(1 for w in toks if w in MALAY_ONLY)
    idn = sum(1 for w in toks if w in INDO_ONLY)
    en = sum(1 for w in toks if w in EN_FUNCTION)
    marker = sum(1 for w in toks if w in MALAY_MARKERS)
    return {"n": len(toks), "ms_only": ms, "id_only": idn, "en_ratio": en / n, "ms_marker_ratio": marker / n}


try:                                    # optional second opinion
    from langdetect import DetectorFactory, detect_langs
    DetectorFactory.seed = 0
    HAVE_LANGDETECT = True
except Exception:                       # pragma: no cover
    HAVE_LANGDETECT = False


def paragraph_is_malay(par: str, max_en: float) -> tuple[bool, dict]:
    """Reject only on POSITIVE evidence of English / Indonesian. No evidence either way -> accept."""
    s = lexicon_scores(par)
    info = dict(s)
    if s["n"] < 4:
        return True, info                                   # too short to judge; inherit doc decision
    if s["en_ratio"] > max_en + 0.10:
        return False, info                                  # English (or heavy code-switching)
    if s["id_only"] >= 2 and s["id_only"] > 1.5 * s["ms_only"]:
        return False, info                                  # Indonesian
    if s["ms_marker_ratio"] < 0.03 and s["ms_only"] == 0 and s["n"] >= 12 and HAVE_LANGDETECT:
        try:                                                # no Malay evidence at all: second opinion
            top = detect_langs(par)[0]
            info["langdetect"] = f"{top.lang}:{top.prob:.2f}"
            if top.lang not in ("ms", "id") and top.prob > 0.9:
                return False, info
        except Exception:
            pass
    return True, info


def language_gate(text: str, cfg: Config) -> tuple[Optional[str], dict]:
    """Keep Malay paragraphs only; reject the document if it is mostly non-Malay or heavily mixed."""
    pars = [p for p in re.split(r"\n{2,}", text) if p.strip()]
    kept, body_total, body_ok = [], 0, 0
    en_acc = Counter()
    for p in pars:
        if p.startswith("## "):
            kept.append(p)
            continue
        ok, info = paragraph_is_malay(p, cfg.max_english_ratio)
        body_total += 1
        en_acc["w"] += info["n"]
        en_acc["en"] += info["en_ratio"] * info["n"]
        if ok:
            body_ok += 1
            kept.append(p)
    if body_total == 0:
        return None, {"reason": "no_body"}
    ratio = body_ok / body_total
    en_ratio = en_acc["en"] / max(1, en_acc["w"])
    info = {"malay_para_ratio": round(ratio, 3), "english_ratio": round(en_ratio, 3)}
    if ratio < cfg.min_malay_para_ratio:
        return None, {**info, "reason": "not_malay"}
    if en_ratio > cfg.max_english_ratio:
        return None, {**info, "reason": "code_switching"}
    # drop headings left without body after paragraph removal
    final = []
    for i, p in enumerate(kept):
        if p.startswith("## ") and (i + 1 == len(kept) or kept[i + 1].startswith("## ")):
            continue
        final.append(p)
    return "\n\n".join(final), info


# =============================================================================================
# Stage 2c - de-duplication (exact + MinHash LSH)
# =============================================================================================
def _shingles(text: str, k: int = 5) -> set[str]:
    w = re.findall(r"\w+", text.lower())
    if len(w) < k:
        return {" ".join(w)} if w else set()
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


class Deduper:
    def __init__(self, threshold: float, num_perm: int):
        self.exact: dict[str, str] = {}
        self.threshold, self.num_perm = threshold, num_perm
        try:
            from datasketch import MinHash, MinHashLSH
            self._MinHash = MinHash
            self.lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
        except Exception:
            log.warning("datasketch not installed -> exact de-duplication only (pip install datasketch)")
            self.lsh = None
        self._n = 0

    def is_duplicate(self, doc_id: str, text: str) -> Optional[str]:
        norm = " ".join(re.findall(r"\w+", text.lower()))
        h = hashlib.sha1(norm.encode()).hexdigest()
        if h in self.exact:
            return f"exact:{self.exact[h]}"
        self.exact[h] = doc_id
        if self.lsh is not None:
            sh = _shingles(text)
            if sh:
                mh = self._MinHash(num_perm=self.num_perm)
                for s in sh:
                    mh.update(s.encode())
                hits = self.lsh.query(mh)
                if hits:
                    return f"near:{hits[0]}"
                self.lsh.insert(doc_id, mh)
        return None


# =============================================================================================
# Stage 3 - DBP-oriented normalisation
# =============================================================================================
# Starter map: informal / SMS / colloquial -> baku. Extend it from the DBP pedoman and from real data
# (--lexicon my_map.json). Entries are deliberately conservative: ambiguous words (dari/daripada,
# bila/apabila, lagi, pun, kan ...) are NOT touched because DBP's rule depends on context.
INFORMAL_TO_BAKU = {
    "tak": "tidak", "xde": "tiada", "takde": "tiada", "tiada-lah": "tiadalah",
    "nak": "hendak", "nk": "hendak", "je": "sahaja", "jer": "sahaja", "saja": "sahaja", "aje": "sahaja",
    "dah": "sudah", "dh": "sudah", "udah": "sudah", "belum-lagi": "belum",
    "yg": "yang", "dgn": "dengan", "dgn-nya": "dengannya", "utk": "untuk", "untk": "untuk", "dlm": "dalam",
    "drpd": "daripada", "kpd": "kepada", "spt": "seperti", "sbb": "sebab", "sbg": "sebagai", "tp": "tetapi",
    "tpi": "tetapi", "tapi": "tetapi", "jgn": "jangan", "jgk": "juga", "jg": "juga", "pd": "pada",
    "sy": "saya", "sya": "saya", "aku": "saya", "kau": "awak", "ko": "awak", "korang": "kamu semua",
    "kitorang": "kami", "kita-orang": "kami", "depa": "mereka", "dorang": "mereka", "diorang": "mereka",
    "camna": "bagaimana", "macam-mana": "bagaimana", "mcm": "macam", "gini": "begini",
    "gitu": "begitu", "kat": "di", "kt": "di", "sikit": "sedikit", "skit": "sedikit", "banyak2": "banyak-banyak",
    "ape": "apa", "ni": "ini", "tu": "itu", "nie": "ini", "tuh": "itu", "lah": "lah",
    "knp": "kenapa", "napa": "mengapa", "bkn": "bukan", "bukannye": "bukannya",
    "ramai-ramai": "ramai-ramai", "smpai": "sampai", "sampe": "sampai", "lps": "lepas",
    "esok-lah": "esoklah", "bln": "bulan", "thn": "tahun", "tgh": "tengah",
    "bg": "bagi", "bgi": "bagi", "ckp": "cakap", "tengok": "lihat",
    "mkn": "makan", "msk": "masuk", "kuar": "keluar", "bwk": "bawa", "bt": "buat", "buat-lah": "buatlah",
    "ade": "ada", "xpe": "tidak mengapa", "takpe": "tidak mengapa", "x-pe": "tidak mengapa",
    "ngn": "dengan", "dgnnya": "dengannya", "sdh": "sudah", "blm": "belum", "brp": "berapa", "dpt": "dapat",
    "dpd": "daripada", "sgt": "sangat", "amat2": "amat-amat", "hmm": "", "lol": "",
}
# 'macam'->'seperti' and 'lepas'->'selepas' and 'tengok'->'lihat' are register changes, only safe in
# running text; the map above is applied on word boundaries outside quotations and codes.
CASE_KEEP_RE = re.compile(r"^[A-Z][a-z]")

# spans never touched by the normaliser (quotations, linguistic codes, formulas, numbers, abbreviations)
PROTECT_RE = re.compile(
    r"(“[^”]{1,400}”|\"[^\"\n]{1,400}\"|‘[^’]{1,300}’|«[^»]{1,300}»"        # quotations
    r"|\{[^{}\n]{1,300}\}"                                                      # {K.Bil*? + P.Bil?} formulas
    r"|\b(?:RSAF[A-Z]*\s?\d*|[A-Z]{1,3}\.[A-Za-z]+\w*)\b"                       # RSAFK1, K.Penerang, F.Komp
    r"|\b\d[\d.,:/-]*\d\b|\b\d\b"                                               # 2,326  10:30  12/10/2025
    r"|\btak\s+(?:transitif|langsung|bernyawa|terhingga|tentu|baku|formal|taksa|gramatis|lazim|berimbuhan)\b"
    r"|`[^`]+`)")
PROTECTED_ABBR = r"(?:Dr|Prof|Tn|Pn|Hj|Hjh|Dato|Datuk|Datin|Tan Sri|Puan|Cik|Bil|No|m\.s|dll|dsb|dsb|spt|cth|bhg|ms|ibid|cf|vs|et al)"


class Normalizer:
    def __init__(self, lexicon_path: str = ""):
        self.map = {k: v for k, v in INFORMAL_TO_BAKU.items() if v and k != v}
        if lexicon_path:
            extra = json.loads(Path(lexicon_path).read_text(encoding="utf-8"))
            self.map.update({k.lower(): v for k, v in extra.items()})
        # build one alternation, longest first
        keys = sorted(self.map, key=len, reverse=True)
        self._re = re.compile(r"(?<![\w-])(" + "|".join(re.escape(k) for k in keys) + r")(?![\w-])", re.I)
        self.hits = 0

    def _swap(self, m: re.Match) -> str:
        w = m.group(1)
        rep = self.map.get(w.lower())
        if rep is None:
            return w
        self.hits += 1
        if w.isupper() and len(w) > 1:
            return w                                # ALL-CAPS = abbreviation (PD, DR, TP): leave untouched
        if w[0].isupper():
            return rep[0].upper() + rep[1:]
        return rep

    def _fix_segment(self, seg: str) -> str:
        seg = self._re.sub(self._swap, seg)
        # reduplication shorthand: orang2 -> orang-orang (lower-case words only; keeps CO2, H2O, mp3)
        def red(m):
            self.hits += 1
            return f"{m.group(1)}-{m.group(1).lower()}"
        seg = re.sub(r"\b([A-Za-z][a-z]{2,})2\b", red, seg)
        return seg

    def normalise_line(self, line: str) -> str:
        parts, last = [], 0
        for m in PROTECT_RE.finditer(line):
            parts.append(self._fix_segment(line[last:m.start()]))
            parts.append(m.group(0))
            last = m.end()
        parts.append(self._fix_segment(line[last:]))
        return self.fix_punctuation("".join(parts))

    @staticmethod
    def fix_punctuation(s: str) -> str:
        placeholders: list[str] = []

        def hold(m):                                    # keep numbers like 2,326 / 10:30 / 3.5 and codes intact
            placeholders.append(m.group(0))
            return f"\x00{len(placeholders) - 1}\x00"
        s = PROTECT_RE.sub(hold, s)
        s = s.replace("…", "...")
        s = re.sub(r"\.{4,}", "...", s)
        s = re.sub(r"(?<!\.)\.\.(?!\.)", ".", s)
        s = re.sub(r"([!?])\1+", r"\1", s)
        s = re.sub(r"\s+([,.;:!?%)\]])", r"\1", s)
        s = re.sub(r"([(\[])\s+", r"\1", s)
        s = re.sub(r"([,;:!?])(?=[A-Za-zÀ-ÿ])", r"\1 ", s)
        s = re.sub(r"(?<=[a-z]{2})\.(?=[A-Z][a-z])", ". ", s)        # 'tamat.Dia' -> 'tamat. Dia'
        s = re.sub(r"\s+[-–—]\s+", " – ", s)
        s = re.sub(r"[ \t]{2,}", " ", s).strip()
        return re.sub(r"\x00(\d+)\x00", lambda m: placeholders[int(m.group(1))], s)

    def normalise_doc(self, text: str) -> str:
        out = []
        for ln in text.split("\n"):
            if ln.startswith("## "):
                out.append("## " + self.normalise_line(ln[3:]))
            elif ln.strip():
                out.append(self.normalise_line(ln))
            else:
                out.append("")
        return "\n".join(out)


def count_informal(text: str, norm: Normalizer) -> int:
    return len(norm._re.findall(PROTECT_RE.sub(" ", text)))


# =============================================================================================
# Stage 4 - chunking, quality score, metadata
# =============================================================================================
class TokenCounter:
    """Exact when a HF tokenizer is given (use the embedder's: BAAI/bge-m3), else a regex approximation."""

    def __init__(self, name: str = ""):
        self.tok = None
        if name:
            try:
                from transformers import AutoTokenizer
                self.tok = AutoTokenizer.from_pretrained(name)
                log.info("token counter: %s", name)
            except Exception as e:
                log.warning("tokenizer %r unavailable (%s) -> regex approximation", name, e)
        self._re = re.compile(r"\w+|[^\w\s]")

    def count(self, s: str) -> int:
        if self.tok is not None:
            return len(self.tok.encode(s, add_special_tokens=False))
        return len(self._re.findall(s))


ABBR_END_RE = re.compile(r"(?:^|\s)(?:" + PROTECTED_ABBR + r"|[A-Z])\.$")
SENT_SPLIT_RE = re.compile(r"(?<=[.!?])[\"”’)]*\s+(?=[\"“‘(]?[A-Z0-9À-Ý])")


def split_sentences(par: str) -> list[str]:
    pieces = SENT_SPLIT_RE.split(par.strip())
    out: list[str] = []
    for p in pieces:
        if out and ABBR_END_RE.search(out[-1]):         # 'Dr.' / 'Prof.' / initials: glue back
            out[-1] += " " + p
        else:
            out.append(p)
    return [s for s in out if s.strip()]


@dataclass
class Chunk:
    text: str
    tokens: int
    section: str = ""


def chunk_document(text: str, tc: TokenCounter, cmin: int, cmax: int, overlap: int) -> list[Chunk]:
    """Sentence-aligned greedy packing into [cmin, cmax] tokens with ~`overlap` tokens carried over."""
    units: list[tuple[str, str, int]] = []      # (sentence, section, tokens)
    section = ""
    for par in re.split(r"\n{2,}", text):
        if par.startswith("## "):
            section = par[3:].strip()
            units.append((section, section, tc.count(section)))
            continue
        for s in split_sentences(par):
            t = tc.count(s)
            if t > cmax:                         # pathological sentence: hard-split on words
                words, buf = s.split(), []
                for w in words:
                    buf.append(w)
                    if tc.count(" ".join(buf)) >= cmax - 20:
                        units.append((" ".join(buf), section, tc.count(" ".join(buf))))
                        buf = []
                if buf:
                    units.append((" ".join(buf), section, tc.count(" ".join(buf))))
            else:
                units.append((s, section, t))
    chunks: list[Chunk] = []
    cur: list[tuple[str, str, int]] = []
    cur_tok = 0

    def emit():
        if cur:
            chunks.append(Chunk(" ".join(u[0] for u in cur), sum(u[2] for u in cur),
                                next((u[1] for u in reversed(cur) if u[1]), "")))

    def tail_overlap(items):
        """Trailing sentences worth >= `overlap` tokens (<= overlap+25); else a word-level tail."""
        acc, sel = 0, []
        for u in reversed(items):
            if acc >= overlap:
                break
            if acc + u[2] > overlap + 25 and sel:
                break
            sel.insert(0, u)
            acc += u[2]
        if acc > overlap + 25:                   # one long sentence: cut a word-level tail
            words = sel[-1][0].split()
            piece = []
            for w in reversed(words):
                piece.insert(0, w)
                if tc.count(" ".join(piece)) >= overlap:
                    break
            sel = [(" ".join(piece), sel[-1][1], tc.count(" ".join(piece)))]
        return sel

    for u in units:
        if cur and cur_tok + u[2] > cmax:
            if cur_tok >= cmin:
                emit()
                cur = tail_overlap(cur)
                cur_tok = sum(x[2] for x in cur)
            # below the minimum: keep growing (a single oversize unit is already bounded above)
        cur.append(u)
        cur_tok += u[2]
    if cur:
        if chunks and cur_tok < cmin // 2:       # tiny tail: fold into previous chunk if it still fits
            prev = chunks[-1]
            new_tok = tc.count(prev.text + " " + " ".join(x[0] for x in cur))
            if new_tok <= cmax + 40:
                chunks[-1] = Chunk(prev.text + " " + " ".join(x[0] for x in cur), new_tok, prev.section)
                return chunks
        emit()
    return chunks


DOMAIN_KEYWORDS = {
    "bahasa_dan_sastera": "bahasa tatabahasa ejaan istilah kamus sintaksis morfologi fonologi semantik ayat perkataan "
                          "sastera puisi novel pantun dewan pustaka kata imbuhan frasa klausa".split(),
    "politik_kerajaan": "kerajaan parlimen menteri pilihan raya politik undi dewan rakyat perdana pakatan parti dasar".split(),
    "ekonomi_perniagaan": "ekonomi bank inflasi pelaburan syarikat pasaran dagangan kewangan perniagaan eksport gaji harga bursa".split(),
    "kesihatan": "hospital kesihatan pesakit doktor penyakit vaksin ubat rawatan klinik wabak kementerian-kesihatan".split(),
    "pendidikan": "sekolah universiti pelajar guru pendidikan kurikulum peperiksaan murid pensyarah kolej".split(),
    "sukan": "sukan pasukan perlawanan skuad liga gol atlet kejohanan pemain jurulatih bola".split(),
    "sains_teknologi": "teknologi sains penyelidikan digital kecerdasan buatan perisian data komputer inovasi".split(),
    "undang_undang_jenayah": "mahkamah polis jenayah tertuduh hukuman undang-undang pendakwaan siasatan ditahan".split(),
    "agama": "islam agama masjid solat zakat ibadah syariah hadis quran haji".split(),
    "sejarah_budaya": "sejarah kerajaan-melayu budaya warisan adat tradisi kesultanan muzium tamadun".split(),
    "alam_sekitar_cuaca": "banjir cuaca hujan alam-sekitar hutan pencemaran iklim bencana tanah-runtuh".split(),
    "hiburan_media": "artis filem drama muzik hiburan lagu pelakon konsert rancangan".split(),
}
CATEGORY_ALIASES = {"sukan": "sukan", "ekonomi": "ekonomi_perniagaan", "politik": "politik_kerajaan",
                    "am": "umum", "nasional": "umum", "dunia": "antarabangsa", "hiburan": "hiburan_media",
                    "pendidikan": "pendidikan", "kesihatan": "kesihatan", "agama": "agama",
                    "teknologi": "sains_teknologi", "jenayah": "undang_undang_jenayah", "mahkamah": "undang_undang_jenayah",
                    "bahasa": "bahasa_dan_sastera", "sastera melayu": "bahasa_dan_sastera", "linguistik": "bahasa_dan_sastera",
                    "bahasa melayu": "bahasa_dan_sastera", "lifestyle": "gaya_hidup", "gaya hidup": "gaya_hidup"}


def classify_domain(title: str, text: str, hint: str) -> str:
    h = hint.strip().lower()
    if h in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[h]
    words = re.findall(r"[\w-]+", (title + " " + title + " " + text[:6000]).lower())
    counts = Counter(words)
    best, best_score = "umum", 0
    for dom, kws in DOMAIN_KEYWORDS.items():
        sc = sum(counts[k] for k in kws)
        if sc > best_score:
            best, best_score = dom, sc
    return best if best_score >= 3 else "umum"


SOURCE_PRIOR = {"wikipedia": 0.85, "rss": 0.80, "web": 0.75, "local": 0.90}


def doc_quality(doc: RawDoc, text: str, lang: dict) -> float:
    """0..1: Malay purity, length, sentence shape, lexical diversity, low noise / informality."""
    words = re.findall(r"\w+", text.lower())
    n = len(words)
    if n == 0:
        return 0.0
    ttr = len(set(words)) / n if n < 600 else len(set(words[:600])) / 600
    sents = [s for p in re.split(r"\n{2,}", text) if not p.startswith("## ") for s in split_sentences(p)]
    avg_len = n / max(1, len(sents))
    shape = 1.0 if 8 <= avg_len <= 35 else max(0.0, 1 - abs(avg_len - 21) / 40)
    length = min(1.0, n / 400)
    purity = min(1.0, lang.get("malay_para_ratio", 1.0)) * (1 - min(1.0, lang.get("english_ratio", 0.0) * 4))
    informal = min(1.0, doc.informal_hits / max(1, n) * 20)
    q = (0.25 * purity + 0.15 * length + 0.15 * shape + 0.15 * min(1.0, ttr / 0.45)
         + 0.15 * (1 - min(1.0, doc.noise_ratio)) + 0.15 * SOURCE_PRIOR.get(doc.source_type, 0.7))
    q -= 0.25 * informal
    return round(max(0.0, min(1.0, q)), 3)


def chunk_quality(doc_q: float, text: str, tokens: int, cmin: int, cmax: int) -> float:
    words = re.findall(r"\w+", text.lower())
    div = len(set(words)) / max(1, len(words))
    fill = 1.0 if cmin <= tokens <= cmax else max(0.4, tokens / cmin if tokens < cmin else cmax / tokens)
    return round(max(0.0, min(1.0, 0.6 * doc_q + 0.2 * min(1.0, div / 0.5) + 0.2 * fill)), 3)


# =============================================================================================
# Orchestration
# =============================================================================================
def process(docs: list[RawDoc], cfg: Config) -> tuple[list[dict], dict, list[dict]]:
    stats: Counter = Counter()
    rejected: list[dict] = []
    norm = Normalizer(cfg.lexicon)
    tc = TokenCounter(cfg.tokenizer)
    dedupe = Deduper(cfg.lsh_threshold, cfg.lsh_perm)
    stats["collected"] = len(docs)

    def reject(d: RawDoc, why: str):
        stats[f"rejected_{why.split(':')[0]}"] += 1
        rejected.append({"url": d.url, "title": d.title, "reason": why})

    # --- 2a/2b: clean + language gate --------------------------------------------------
    staged: list[tuple[RawDoc, str]] = []
    for d in docs:
        try:
            text, d.noise_ratio = clean_document(d.text)
            if len(text.split()) < cfg.min_words:
                reject(d, "too_short")
                continue
            text, info = language_gate(text, cfg)
            if text is None:
                reject(d, info.get("reason", "language"))
                continue
            if len(text.split()) < cfg.min_words:
                reject(d, "too_short_after_language")
                continue
            d.lang_info = info
            d.informal_hits = count_informal(text, norm)
            staged.append((d, text))
        except Exception:
            log.exception("doc failed (skipped): %s", d.url)
            reject(d, "error")
    stats["after_clean_and_language"] = len(staged)

    # --- 2c: de-duplication (best-quality copy wins) ---------------------------------------
    for d, t in staged:
        d.quality = doc_quality(d, t, d.lang_info)
    staged.sort(key=lambda x: x[0].quality, reverse=True)
    uniq: list[tuple[RawDoc, str]] = []
    for d, t in staged:
        dup = dedupe.is_duplicate(d.url, t)
        if dup:
            reject(d, f"duplicate:{dup}")
            continue
        uniq.append((d, t))
    stats["after_dedup"] = len(uniq)

    # --- 3 + 4: normalise -> chunk -> annotate --------------------------------------------
    out: list[dict] = []
    seen_chunks: set[str] = set()
    for d, t in uniq:
        try:
            t = norm.normalise_doc(t)
            doc_id = hashlib.sha1(d.url.encode()).hexdigest()[:12]
            domain = classify_domain(d.title, t, d.category_hint)
            for i, ch in enumerate(chunk_document(t, tc, cfg.chunk_min, cfg.chunk_max, cfg.chunk_overlap)):
                h = hashlib.sha1(re.sub(r"\W+", "", ch.text.lower()).encode()).hexdigest()
                if h in seen_chunks:
                    stats["dup_chunks_dropped"] += 1
                    continue
                seen_chunks.add(h)
                q = chunk_quality(d.quality, ch.text, ch.tokens, cfg.chunk_min, cfg.chunk_max)
                if q < cfg.min_quality:
                    stats["low_quality_chunks_dropped"] += 1
                    continue
                out.append({
                    "id": f"{doc_id}-{i:03d}",
                    "text": ch.text,
                    "metadata": {
                        "source_url": d.url, "title": d.title, "published": d.published,
                        "domain_category": domain, "quality_score": q,
                        "source_type": d.source_type, "source_name": d.source_name,
                        "section": ch.section, "chunk_index": i, "n_tokens": ch.tokens,
                        "language": "ms", "doc_id": doc_id,
                    },
                })
        except Exception:
            log.exception("normalise/chunk failed (skipped): %s", d.url)
            reject(d, "error")
    stats["chunks_written"] = len(out)
    stats["informal_replacements"] = norm.hits
    return out, dict(stats), rejected


def write_jsonl(path: str, rows: Iterable[dict]) -> None:
    tmp = Path(path + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(path)


async def amain(cfg: Config) -> int:
    t0 = time.time()
    docs = await collect_all(cfg)
    if not docs:
        log.error("nothing collected - check network / allow-list / config")
        return 1
    rows, stats, rejected = process(docs, cfg)
    write_jsonl(cfg.out, rows)
    if cfg.rejected:
        write_jsonl(cfg.rejected, rejected)
    by_dom = Counter(r["metadata"]["domain_category"] for r in rows)
    by_src = Counter(r["metadata"]["source_type"] for r in rows)
    report = {"seconds": round(time.time() - t0, 1), **stats, "chunks_by_domain": dict(by_dom),
              "chunks_by_source": dict(by_src),
              "rejection_reasons": dict(Counter(r["reason"].split(":")[0] for r in rejected))}
    Path(cfg.report).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("DONE %s", json.dumps(report, ensure_ascii=False))
    log.info("wrote %d chunks -> %s", len(rows), cfg.out)
    return 0


def parse_args(argv=None) -> Config:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="JSON config (keys = Config fields; CLI flags override)")
    ap.add_argument("--out"), ap.add_argument("--report"), ap.add_argument("--rejected")
    ap.add_argument("--wiki-limit", type=int), ap.add_argument("--wiki-random", type=int)
    ap.add_argument("--wiki-category", action="append", help="repeatable")
    ap.add_argument("--wiki-depth", type=int)
    ap.add_argument("--feed", action="append", help="NAME=URL (repeatable); replaces the default feeds")
    ap.add_argument("--no-default-feeds", action="store_true")
    ap.add_argument("--offline-dir"), ap.add_argument("--lexicon"), ap.add_argument("--tokenizer")
    ap.add_argument("--max-docs", type=int), ap.add_argument("--min-quality", type=float)
    ap.add_argument("--concurrency", type=int), ap.add_argument("--delay", type=float)
    ap.add_argument("--ignore-ai-optout", action="store_true")
    ap.add_argument("--user-agent")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    cfg = Config.from_file(a.config) if a.config else Config()
    for key in ("out", "report", "rejected", "wiki_limit", "wiki_random", "wiki_depth", "offline_dir", "lexicon",
                "tokenizer", "max_docs", "min_quality", "concurrency", "delay", "user_agent"):
        v = getattr(a, key, None)
        if v is not None:
            setattr(cfg, key, v)
    if a.wiki_category:
        cfg.wiki_categories = a.wiki_category
    if a.no_default_feeds:
        cfg.feeds = []
    if a.feed:
        cfg.feeds = [{"name": f.split("=", 1)[0], "url": f.split("=", 1)[1], "category": ""} for f in a.feed]
    if a.ignore_ai_optout:
        cfg.ignore_ai_optout = True
    return cfg


def main(argv=None) -> int:
    cfg = parse_args(argv)
    try:
        return asyncio.run(amain(cfg))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
