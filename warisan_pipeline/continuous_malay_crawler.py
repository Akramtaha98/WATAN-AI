#!/usr/bin/env python3
"""
continuous_malay_crawler.py  --  autonomous Bahasa Melayu knowledge-base updater (daemon)
=========================================================================================

Every `interval_min` minutes (default 20, +/-10 % jitter) one crawl cycle runs:

    RSS feeds (Utusan, Kosmo, Astro Awani, Berita Harian ...)  +  Wikipedia (ms) recent changes
        |  skip URLs already in SQLite (crawled_history.db)          -> never re-scrape
        v
    fetch article -> strip boilerplate -> language verification (fastText/langdetect + Malay lexicon
        gate: Malay only, no Indonesian / English / heavy code-switching) -> >=150 words -> quality
        score -> exact-content & per-chunk de-duplication
        v
    DBP-baku normalisation -> sentence-aligned chunks (250-350 BGE-M3 tokens, 40 overlap) + metadata
        v
    append to data/live_knowledge_chunks.jsonl   (always; source of truth)
    upsert into ChromaDB `general_knowledge_bge_m3` with BAAI/bge-m3   (optional, --chroma)

Reuses the tested building blocks of `malay_rag_pipeline.py` (must sit in the same folder): Fetcher
(robots.txt, AI-crawler opt-out, per-host politeness, exponential-backoff retries), clean_document,
language_gate, Normalizer, TokenCounter, chunk_document, classify_domain, quality scores.

Compliance defaults: robots.txt is honoured; hosts whose robots.txt opts out of AI-training crawlers are
skipped (re-checked every 12 h); max 1 request / 1.5 s / host; a contact address is sent in the
User-Agent.  News articles are copyrighted: use the chunks for retrieval, always cite `source_url`, and
do not republish full texts.  Wikipedia text is CC BY-SA (keep url + title).

Usage
-----
    python continuous_malay_crawler.py --init-config            # writes crawler_config.json, edit feeds there
    python continuous_malay_crawler.py --once -v                # one cycle (test)
    nohup python continuous_malay_crawler.py > crawler.out 2>&1 &   # daemon (SIGTERM/SIGINT = clean stop)
    python continuous_malay_crawler.py --backfill-chroma        # (re)index the JSONL into Chroma, idempotent

`crawler_config.json` is re-read at the start of every cycle, so feeds / thresholds / interval can be
changed without restarting.  Paths and the Chroma settings are read once at start-up.

IMPORTANT (Chroma): a ChromaDB PersistentClient directory must not be written by one process while another
process serves from it.  By default Chroma indexing is OFF and, when enabled, writes to its own folder
(data/chroma_live).  Do not point it at the directory the running API uses.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import dataclasses
import fcntl
import hashlib
import json
import logging
import logging.handlers
import os
import random
import re
import signal
import sqlite3
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import AsyncIterator, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import malay_rag_pipeline as P
except ImportError as e:                                   # pragma: no cover
    raise SystemExit(f"malay_rag_pipeline.py must be in the same folder as this script ({e})")

log = logging.getLogger("warisan.crawler")


def ev(tag: str, msg: str, level: int = logging.INFO) -> None:
    """Structured activity line: [Scraped] / [Filtered] / [Chunked] / [Indexed] / ..."""
    log.log(level, "[%s] %s", tag, msg)


# ════════════════════════════════════════════════════════════════════════════
# Configuration (hot-reloaded JSON)
# ════════════════════════════════════════════════════════════════════════════
DEFAULT_FEEDS = [
    {"name": "utusan", "url": "https://www.utusan.com.my/feed/", "category": "", "enabled": True, "body_selector": ""},
    {"name": "kosmo", "url": "https://www.kosmo.com.my/feed/", "category": "", "enabled": True, "body_selector": ""},
    {"name": "astro_awani", "url": "https://www.astroawani.com/rss/latest/public", "category": "", "enabled": True,
     "body_selector": "div.article-body-field"},
    {"name": "berita_harian", "url": "https://www.bharian.com.my/rss/latest", "category": "", "enabled": False,
     "body_selector": "", "_note": "URL not verified; auto-skipped if robots.txt disallows / opts out of AI crawlers"},
]


@dataclass
class DaemonConfig:
    # scheduling
    interval_min: float = 20.0
    interval_jitter: float = 0.10
    cycle_timeout_min: float = 45.0
    max_articles_per_cycle: int = 200
    # storage
    db_path: str = "data/crawled_history.db"
    out_path: str = "data/live_knowledge_chunks.jsonl"
    log_path: str = "logs/crawler.log"
    metrics_path: str = "data/crawler_metrics.json"
    lock_path: str = "data/crawler.lock"
    # network
    user_agent: str = "WarisanBot/1.0 (UKM WaRiSAN Melayu research; akramtaha30@gmail.com)"
    concurrency: int = 4
    delay: float = 1.5
    retries: int = 4
    timeout: float = 30.0
    ignore_ai_optout: bool = False
    # filtering
    min_words: int = 150
    min_doc_quality: float = 0.45
    min_chunk_quality: float = 0.50
    max_age_days: int = 7
    fetch_full_below_words: int = 250
    max_english_ratio: float = 0.10
    min_malay_para_ratio: float = 0.70
    fasttext_model: str = ""                  # path to lid.176.ftz / lid.176.bin (optional)
    lang_min_conf: float = 0.80
    # chunking
    chunk_min: int = 250
    chunk_max: int = 350
    chunk_overlap: int = 40
    tokenizer: str = "BAAI/bge-m3"
    lexicon: str = ""
    # chroma (optional)
    chroma_enable: bool = False
    chroma_dir: str = "data/chroma_live"
    chroma_collection: str = "general_knowledge_bge_m3"
    embed_model: str = "BAAI/bge-m3"
    embed_device: str = "cuda"
    embed_fp16: bool = True
    embed_batch: int = 16
    # Public DBP document discovery is opt-in and inventory-backed.
    dbp_documents: dict = field(default_factory=dict)
    # sources
    feeds: list = field(default_factory=lambda: [dict(f) for f in DEFAULT_FEEDS])
    wikipedia: dict = field(default_factory=lambda: {
        "enabled": True, "api": "https://ms.wikipedia.org/w/api.php", "max_per_cycle": 60,
        "min_bytes": 1200, "cooldown_hours": 24})

    @classmethod
    def load(cls, path: str) -> "DaemonConfig":
        cfg = cls()
        p = Path(path)
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            for k, v in data.items():
                if k.startswith("_"):
                    continue
                if not hasattr(cfg, k):
                    raise ValueError(f"unknown config key: {k}")
                setattr(cfg, k, v)
        return cfg

    def to_json(self) -> str:
        return json.dumps(dataclasses.asdict(self), indent=2, ensure_ascii=False)


# ════════════════════════════════════════════════════════════════════════════
# SQLite state: URLs, content hashes, chunk hashes, feed health, cursors
# ════════════════════════════════════════════════════════════════════════════
class StateDB:
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS urls(
        url TEXT PRIMARY KEY, source TEXT, title TEXT, status TEXT, reason TEXT,
        content_hash TEXT, revid INTEGER DEFAULT 0, first_seen REAL, last_scraped REAL, n_chunks INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS content_hashes(hash TEXT PRIMARY KEY, url TEXT);
    CREATE TABLE IF NOT EXISTS chunk_hashes(hash TEXT PRIMARY KEY, doc_id TEXT);
    CREATE INDEX IF NOT EXISTS idx_chunk_doc ON chunk_hashes(doc_id);
    CREATE TABLE IF NOT EXISTS feed_health(
        name TEXT PRIMARY KEY, fails INTEGER DEFAULT 0, next_try REAL DEFAULT 0, last_ok REAL, last_error TEXT);
    CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS pending_wiki(title TEXT PRIMARY KEY, url TEXT, revid INTEGER);
    CREATE TABLE IF NOT EXISTS pending_rss(url TEXT PRIMARY KEY, payload TEXT);
    """

    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._c = sqlite3.connect(path, check_same_thread=False, isolation_level=None)   # autocommit
        self._lock = threading.Lock()
        with self._lock:
            self._c.execute("PRAGMA journal_mode=WAL")
            self._c.execute("PRAGMA synchronous=NORMAL")
            self._c.executescript(self.SCHEMA)

    def _q(self, sql: str, args: tuple = ()) -> list[tuple]:
        with self._lock:
            return self._c.execute(sql, args).fetchall()

    def close(self) -> None:
        with self._lock:
            self._c.close()

    # urls
    def url_row(self, url: str) -> Optional[dict]:
        r = self._q("SELECT status, reason, revid, last_scraped, content_hash FROM urls WHERE url=?", (url,))
        return dict(zip(("status", "reason", "revid", "last_scraped", "content_hash"), r[0])) if r else None

    def mark_url(self, url: str, source: str, title: str, status: str, reason: str = "",
                 content_hash: str = "", revid: int = 0, n_chunks: int = 0) -> None:
        now = time.time()
        self._q("""INSERT INTO urls(url,source,title,status,reason,content_hash,revid,first_seen,last_scraped,n_chunks)
                   VALUES(?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(url) DO UPDATE SET source=excluded.source,title=excluded.title,status=excluded.status,
                   reason=excluded.reason,content_hash=excluded.content_hash,revid=excluded.revid,
                   last_scraped=excluded.last_scraped,n_chunks=excluded.n_chunks""",
                (url, source, title[:300], status, reason, content_hash, revid, now, now, n_chunks))

    # hashes
    def hash_owner(self, h: str) -> Optional[str]:
        r = self._q("SELECT url FROM content_hashes WHERE hash=?", (h,))
        return r[0][0] if r else None

    def add_hash(self, h: str, url: str) -> None:
        self._q("INSERT OR REPLACE INTO content_hashes(hash,url) VALUES(?,?)", (h, url))

    def chunk_dup(self, h: str, doc_id: str) -> bool:
        r = self._q("SELECT doc_id FROM chunk_hashes WHERE hash=?", (h,))
        return bool(r) and r[0][0] != doc_id

    def set_chunk_hashes(self, doc_id: str, hashes: list[str]) -> None:
        with self._lock:
            self._c.execute("DELETE FROM chunk_hashes WHERE doc_id=?", (doc_id,))
            self._c.executemany("INSERT OR IGNORE INTO chunk_hashes(hash,doc_id) VALUES(?,?)", [(h, doc_id) for h in hashes])

    # feed health
    def feed_next_try(self, name: str) -> float:
        r = self._q("SELECT next_try FROM feed_health WHERE name=?", (name,))
        return r[0][0] if r else 0.0

    def feed_ok(self, name: str) -> None:
        self._q("""INSERT INTO feed_health(name,fails,next_try,last_ok,last_error) VALUES(?,0,0,?,'')
                   ON CONFLICT(name) DO UPDATE SET fails=0,next_try=0,last_ok=excluded.last_ok,last_error=''""",
                (name, time.time()))

    def feed_fail(self, name: str, error: str, backoff_s: float) -> int:
        r = self._q("SELECT fails FROM feed_health WHERE name=?", (name,))
        fails = (r[0][0] if r else 0) + 1
        self._q("""INSERT INTO feed_health(name,fails,next_try,last_error) VALUES(?,?,?,?)
                   ON CONFLICT(name) DO UPDATE SET fails=excluded.fails,next_try=excluded.next_try,last_error=excluded.last_error""",
                (name, fails, time.time() + backoff_s, error[:200]))
        return fails

    # meta + counts
    def meta_get(self, k: str, default: str = "") -> str:
        r = self._q("SELECT v FROM meta WHERE k=?", (k,))
        return r[0][0] if r else default

    def meta_set(self, k: str, v: str) -> None:
        self._q("INSERT OR REPLACE INTO meta(k,v) VALUES(?,?)", (k, v))

    def enqueue_rss(self, payload: dict) -> None:
        self._q("INSERT OR IGNORE INTO pending_rss VALUES(?,?)", (payload["url"], json.dumps(payload)))

    def pending_rss(self) -> list:
        return [json.loads(row[0]) for row in self._q("SELECT payload FROM pending_rss ORDER BY rowid")]

    def ack_rss(self, url: str) -> None:
        self._q("DELETE FROM pending_rss WHERE url=?", (url,))

    def enqueue_wiki(self, changes: dict, cursor: str) -> None:
        # Commit discovery and cursor together. Processing limits and crashes leave
        # queued revisions available next cycle, including cooldown-deferred items.
        with self._lock, self._c:
            self._c.execute("BEGIN IMMEDIATE")
            try:
                for title, change in changes.items():
                    url = "https://ms.wikipedia.org/wiki/" + title.replace(" ", "_")
                    self._c.execute("INSERT INTO pending_wiki VALUES(?,?,?) ON CONFLICT(title) DO UPDATE SET revid=MAX(revid,excluded.revid)",
                                    (title, url, change["revid"]))
                self._c.execute("INSERT OR REPLACE INTO meta VALUES('wiki_rc_cursor',?)", (cursor,))
                self._c.commit()
            except BaseException:
                self._c.rollback()
                raise

    def pending_wiki(self) -> list:
        return self._q("SELECT title,url,revid FROM pending_wiki ORDER BY revid")

    def ack_wiki(self, url: str, revision: int) -> None:
        self._q("DELETE FROM pending_wiki WHERE url=? AND revid<=?", (url, revision))

    def counts(self) -> dict:
        r = self._q("SELECT status, COUNT(*), COALESCE(SUM(n_chunks),0) FROM urls GROUP BY status")
        return {s: {"urls": n, "chunks": c} for s, n, c in r}


# ════════════════════════════════════════════════════════════════════════════
# Helpers
# ════════════════════════════════════════════════════════════════════════════
_TRACKING = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|source$|igshid|ocid)", re.I)


def canonical_url(url: str) -> str:
    p = urlparse(url.strip())
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not _TRACKING.match(k)]
    path = p.path.rstrip("/") or "/"
    return urlunparse((p.scheme.lower(), p.netloc.lower(), path, "", urlencode(q), ""))


def sha1(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Item:
    doc: "P.RawDoc"
    revid: int = 0


@dataclass
class Outcome:
    status: str                       # indexed | rejected
    reason: str = ""
    doc_id: str = ""
    content_hash: str = ""
    chunks: list = field(default_factory=list)


# ════════════════════════════════════════════════════════════════════════════
# Language verification (fastText -> langdetect -> lexicon only)
# ════════════════════════════════════════════════════════════════════════════
class LangVerifier:
    """Document-level language check on top of the paragraph-level lexicon gate in malay_rag_pipeline.
    fastText/langdetect cannot reliably split Malay from Indonesian, so they are used to reject clearly
    NON-Malay/Indonesian text (English, Arabic, Chinese...) and the lexicon decides Malay vs Indonesian."""

    def __init__(self, model_path: str, min_conf: float):
        self.min_conf, self.ft, self.ld = min_conf, None, None
        if model_path and Path(model_path).exists():
            try:
                import fasttext
                self.ft = fasttext.load_model(model_path)
                log.info("language id: fastText (%s)", model_path)
            except Exception as e:
                log.warning("fastText unavailable (%s)", e)
        if self.ft is None:
            try:
                from langdetect import DetectorFactory, detect_langs
                DetectorFactory.seed = 0
                self.ld = detect_langs
                log.info("language id: langdetect")
            except Exception:
                log.info("language id: lexicon gate only (install fasttext or langdetect for a second opinion)")

    def _probs(self, sample: str) -> dict[str, float]:
        if self.ft is not None:
            labels, probs = self.ft.predict(sample.replace("\n", " "), k=3)
            return {l.replace("__label__", ""): float(p) for l, p in zip(labels, probs)}
        if self.ld is not None:
            return {x.lang: float(x.prob) for x in self.ld(sample)}
        return {}

    def verify(self, text: str) -> tuple[bool, str]:
        sc = P.lexicon_scores(text)
        if sc["id_only"] >= 3 and sc["id_only"] > sc["ms_only"]:
            return False, "indonesian"
        if sc["en_ratio"] > 0.25:
            return False, "english"
        sample = " ".join(text.split()[:350])
        try:
            probs = self._probs(sample)
        except Exception:
            return True, "lid_error"
        if not probs:
            return True, "lexicon_only"
        malayic = probs.get("ms", 0.0) + probs.get("id", 0.0) + probs.get("jv", 0.0) * 0.5 + probs.get("su", 0.0) * 0.5
        top_lang, top_p = max(probs.items(), key=lambda kv: kv[1])
        if malayic >= self.min_conf:
            return True, f"{top_lang}:{top_p:.2f}"
        if top_p >= 0.6 and top_lang not in ("ms", "id"):
            return False, f"{top_lang}:{top_p:.2f}"
        # low-confidence mixed result: accept only with clear Malay lexical evidence
        ok = sc["ms_marker_ratio"] >= 0.06 and sc["ms_only"] >= 2
        return ok, f"low_conf:{top_lang}:{top_p:.2f}"


# ════════════════════════════════════════════════════════════════════════════
# Chroma indexer (optional)
# ════════════════════════════════════════════════════════════════════════════
class ChromaIndexer:
    def __init__(self, cfg: DaemonConfig):
        import chromadb
        from sentence_transformers import SentenceTransformer
        device = cfg.embed_device
        try:
            import torch
            if device.startswith("cuda") and not torch.cuda.is_available():
                device = "cpu"
        except ImportError:
            device = "cpu"
        self.model = SentenceTransformer(cfg.embed_model, device=device)
        self.model.max_seq_length = 512
        if cfg.embed_fp16 and device.startswith("cuda"):
            self.model.half()
        client = chromadb.PersistentClient(path=cfg.chroma_dir)
        self.col = client.get_or_create_collection(cfg.chroma_collection, metadata={"hnsw:space": "cosine"})
        self.batch = cfg.embed_batch
        log.info("chroma ready: %s/%s (%d items) embedder=%s on %s", cfg.chroma_dir, cfg.chroma_collection,
                 self.col.count(), cfg.embed_model, device)

    def upsert(self, doc_id: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        old_ids = self.col.get(where={"doc_id": doc_id}, include=[])["ids"]
        texts = [r["text"] for r in rows]
        emb = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True, batch_size=self.batch)
        self.col.upsert(ids=[r["id"] for r in rows], documents=texts,
                        embeddings=[e.tolist() for e in emb], metadatas=[r["metadata"] for r in rows])
        stale = set(old_ids) - {r["id"] for r in rows}
        if stale:
            self.col.delete(ids=list(stale))
        return len(rows)

    def count(self) -> int:
        return self.col.count()


# ════════════════════════════════════════════════════════════════════════════
# The daemon
# ════════════════════════════════════════════════════════════════════════════
class CrawlerDaemon:
    def __init__(self, cfg: DaemonConfig, config_path: str, *, fetcher=None, indexer=None):
        self.cfg, self.config_path = cfg, config_path
        self.db = StateDB(cfg.db_path)
        self.stop_evt = asyncio.Event()
        self.dbp_source = None
        self.cycle_no = 0
        self.totals: Counter = Counter()
        self._fetcher_override, self._indexer_override = fetcher, indexer
        self.fx: Optional[P.Fetcher] = None
        self.indexer = indexer
        self._lock_fh = None
        self.pcfg = self._pipeline_cfg()
        self.norm = P.Normalizer(cfg.lexicon)
        self.tc = P.TokenCounter(cfg.tokenizer)
        self.lang = LangVerifier(cfg.fasttext_model, cfg.lang_min_conf)

    # ---- setup ----------------------------------------------------------------------
    def _pipeline_cfg(self) -> "P.Config":
        c = self.cfg
        return P.Config(user_agent=c.user_agent, timeout=c.timeout, concurrency=c.concurrency, delay=c.delay,
                        retries=c.retries, ignore_ai_optout=c.ignore_ai_optout, min_words=c.min_words,
                        min_malay_para_ratio=c.min_malay_para_ratio, max_english_ratio=c.max_english_ratio,
                        chunk_min=c.chunk_min, chunk_max=c.chunk_max, chunk_overlap=c.chunk_overlap,
                        tokenizer=c.tokenizer, lexicon=c.lexicon, min_quality=c.min_chunk_quality)

    def _acquire_lock(self) -> None:
        Path(self.cfg.lock_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock_fh = open(self.cfg.lock_path, "w")
        try:
            fcntl.flock(self._lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit(f"another crawler instance already holds {self.cfg.lock_path}")
        self._lock_fh.write(str(os.getpid()))
        self._lock_fh.flush()

    def _install_signals(self) -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):
                loop.add_signal_handler(sig, lambda s=sig: self._request_stop(s))

    def _request_stop(self, sig) -> None:
        if not self.stop_evt.is_set():
            ev("Shutdown", f"signal {getattr(sig, 'name', sig)} received - finishing the current document, then exiting")
            self.stop_evt.set()

    async def _sleep(self, seconds: float) -> None:
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(self.stop_evt.wait(), timeout=seconds)

    # ---- main loop ------------------------------------------------------------------
    async def run(self, once: bool = False) -> None:
        self._acquire_lock()
        self._install_signals()
        self.fx = self._fetcher_override or P.Fetcher(self.pcfg)
        if self.cfg.chroma_enable and self.indexer is None:
            self.indexer = await asyncio.to_thread(ChromaIndexer, self.cfg)
        ev("Start", f"interval={self.cfg.interval_min} min, out={self.cfg.out_path}, db={self.cfg.db_path}, "
                    f"chroma={'on' if self.indexer else 'off'}, pid={os.getpid()}")
        consecutive_failures = 0
        try:
            while not self.stop_evt.is_set():
                t0 = time.monotonic()
                try:
                    self.cfg = DaemonConfig.load(self.config_path)          # hot reload (feeds, thresholds, interval)
                    self.pcfg = self._pipeline_cfg()
                    await asyncio.wait_for(self.cycle(), timeout=self.cfg.cycle_timeout_min * 60)
                    consecutive_failures = 0
                except asyncio.TimeoutError:
                    consecutive_failures += 1
                    ev("Error", f"cycle exceeded {self.cfg.cycle_timeout_min} min and was aborted", logging.ERROR)
                except Exception:
                    consecutive_failures += 1
                    log.exception("[Error] cycle failed (%d in a row)", consecutive_failures)
                if once:
                    break
                base = self.cfg.interval_min * 60
                wait = base * (1 + random.uniform(-self.cfg.interval_jitter, self.cfg.interval_jitter))
                if consecutive_failures:
                    wait = min(3600, wait * 2 ** min(consecutive_failures, 4))     # back off after failing cycles
                ev("Sleep", f"next cycle in {wait / 60:.1f} min (cycle took {time.monotonic() - t0:.0f}s)")
                await self._sleep(wait)
        finally:
            await self.shutdown()

    async def shutdown(self) -> None:
        with contextlib.suppress(Exception):
            if self.fx is not None and self._fetcher_override is None:
                await self.fx.aclose()
        self._write_metrics()
        if self.dbp_source:
            self.dbp_source.close()
        with contextlib.suppress(Exception):
            self.db.close()
        with contextlib.suppress(Exception):
            if self._lock_fh:
                fcntl.flock(self._lock_fh, fcntl.LOCK_UN)
                self._lock_fh.close()
        ev("Stop", f"clean exit after {self.cycle_no} cycle(s); lifetime {dict(self.totals)}")

    # ---- one cycle ------------------------------------------------------------------
    async def cycle(self) -> None:
        self.cycle_no += 1
        t0 = time.monotonic()
        st: Counter = Counter()
        filtered: Counter = Counter()
        ev("Cycle", f"#{self.cycle_no} start ({now_iso()})")
        sources = ([self._rss_items(st), self._wiki_items(st)] if self.cycle_no % 2 else
                   [self._wiki_items(st), self._rss_items(st)])
        # Round-robin sources: a busy RSS feed must not consume the whole cycle
        # before Wikipedia is even checked. Close generators on caps/cancellation.
        if getattr(self.cfg, "dbp_documents", {}).get("enabled"):
            sources.append(self._dbp_items())
        active = list(sources)
        try:
            while active and not self.stop_evt.is_set() and st["scraped"] < self.cfg.max_articles_per_cycle:
                for src in list(active):
                    if self.stop_evt.is_set() or st["scraped"] >= self.cfg.max_articles_per_cycle:
                        break
                    try:
                        item = await anext(src)
                    except StopAsyncIteration:
                        active.remove(src)
                        continue
                    st["scraped"] += 1
                    d = item.doc
                    ev("Scraped", f"{d.source_name:<14} {len(d.text.split()):>5} words | {d.title[:70]} | {d.url}")
                    await self._handle(item, st, filtered)
        finally:
            for src in sources:
                await src.aclose()
        self.totals.update(st)
        self._write_metrics(st, filtered)
        dt = time.monotonic() - t0
        ev("Cycle", f"#{self.cycle_no} done in {dt:.0f}s | Scraped={st['scraped']} Filtered={st['filtered']} "
                    f"({', '.join(f'{k}={v}' for k, v in filtered.most_common()) or '-'}) Chunked={st['chunked']} "
                    f"Indexed={st['indexed']} chroma={st['chroma']} | skipped_seen={st['skipped_seen']} "
                    f"feed_errors={st['feed_errors']}")

    async def _handle(self, item: Item, st: Counter, filtered: Counter) -> None:
        d = item.doc
        try:
            out: Outcome = await asyncio.to_thread(self._process, item)
        except Exception:
            log.exception("[Error] processing failed (will retry next cycle): %s", d.url)
            if d.source_type in ("dbp_document", "dbp_provided") and self.dbp_source:
                self.dbp_source.fail(d.url, "processing_failed")
            st["errors"] += 1
            return
        if out.status == "rejected":
            st["filtered"] += 1
            filtered[out.reason.split(":")[0]] += 1
            ev("Filtered", f"{out.reason} | {d.title[:60]} | {d.url}")
            self.db.mark_url(d.url, d.source_name, d.title, "rejected", out.reason, out.content_hash, item.revid)
            if d.source_type in ("dbp_document", "dbp_provided") and self.dbp_source:
                self.dbp_source.mark(d.url, "rejected", out.reason)
            self.db.ack_wiki(d.url, item.revid)
            self.db.ack_rss(d.url)
            return
        st["chunked"] += len(out.chunks)
        ev("Chunked", f"{len(out.chunks)} chunks ({sum(c['metadata']['n_tokens'] for c in out.chunks)} tokens) | {d.title[:60]}")
        await asyncio.to_thread(self._append_jsonl, out.chunks)
        st["indexed"] += len(out.chunks)
        ev("Indexed", f"{len(out.chunks)} chunks -> {self.cfg.out_path}")
        if self.indexer is not None:
            try:
                n = await asyncio.to_thread(self.indexer.upsert, out.doc_id, out.chunks)
                st["chroma"] += n
                ev("Indexed", f"{n} chunks -> chroma:{self.cfg.chroma_collection}")
            except Exception:
                log.exception("[Error] chroma upsert failed (chunks are safe in the JSONL; run --backfill-chroma later)")
                st["chroma_errors"] += 1
                return  # keep the queue entry; never acknowledge failed ingestion
        self.db.set_chunk_hashes(out.doc_id, [sha1(re.sub(r"\W+", "", row["text"].lower())) for row in out.chunks])
        self.db.add_hash(out.content_hash, d.url)
        self.db.mark_url(d.url, d.source_name, d.title, "indexed", "", out.content_hash, item.revid, len(out.chunks))
        if d.source_type in ("dbp_document", "dbp_provided") and self.dbp_source:
            self.dbp_source.mark(d.url, "exported", "JSONL flushed; API Chroma ingestion pending", len(out.chunks))
        self.db.ack_wiki(d.url, item.revid)
        self.db.ack_rss(d.url)

    # ---- processing (CPU, runs in a worker thread) ----------------------------------------------
    def _process(self, item: Item) -> Outcome:
        cfg, d = self.cfg, item.doc
        text, d.noise_ratio = P.clean_document(d.text)
        minimum_words = 12 if d.source_type in ("dbp_document", "dbp_provided") else cfg.min_words
        if len(text.split()) < minimum_words:
            return Outcome("rejected", "too_short")
        ok, why = self.lang.verify(text)
        if not ok:
            return Outcome("rejected", f"language:{why}")
        gated, info = P.language_gate(text, self.pcfg)
        if gated is None:
            return Outcome("rejected", info.get("reason", "not_malay"))
        text = gated
        if len(text.split()) < minimum_words:
            return Outcome("rejected", "too_short_after_language")
        d.lang_info = info
        d.informal_hits = P.count_informal(text, self.norm)
        d.quality = P.doc_quality(d, text, info)
        if d.quality < (0.20 if d.source_type in ("dbp_document", "dbp_provided") else cfg.min_doc_quality):
            return Outcome("rejected", f"low_quality:{d.quality}")
        chash = sha1(re.sub(r"\W+", "", text.lower()))
        owner = self.db.hash_owner(chash)
        if owner and owner != d.url:
            return Outcome("rejected", "duplicate_content", content_hash=chash)
        text = self.norm.normalise_doc(text)
        doc_id = sha1(d.url)[:12]
        domain = P.classify_domain(d.title, text, d.category_hint)
        scraped = now_iso()
        epoch = int(time.time())
        rows, hashes = [], []
        for i, ch in enumerate(P.chunk_document(text, self.tc, cfg.chunk_min, cfg.chunk_max, cfg.chunk_overlap)):
            h = sha1(re.sub(r"\W+", "", ch.text.lower()))
            if self.db.chunk_dup(h, doc_id):
                continue
            q = P.chunk_quality(d.quality, ch.text, ch.tokens, cfg.chunk_min, cfg.chunk_max)
            if q < (0.20 if d.source_type in ("dbp_document", "dbp_provided") else cfg.min_chunk_quality):
                continue
            cid = f"{doc_id}-{item.revid or chash[:12]}-{i:03d}"
            hashes.append(h)
            rows.append({"id": cid, "text": ch.text, "metadata": {
                "chunk_id": cid, "source_url": d.url, "title": d.title, "domain_category": domain,
                "scraped_at_timestamp": scraped, "scraped_at_epoch": epoch, "published": d.published,
                "source_type": d.source_type, "source_name": d.source_name, "quality_score": q,
                "section": ch.section, "chunk_index": i, "n_tokens": ch.tokens, "language": "ms",
                "doc_id": doc_id, "revid": item.revid, "document_version": str(item.revid or chash[:12])}})
        if not rows:
            return Outcome("rejected", "no_usable_chunks", content_hash=chash)
        rows[-1]["document_end"] = True
        rows[-1]["document_ids"] = [r["id"] for r in rows]
        return Outcome("indexed", doc_id=doc_id, content_hash=chash, chunks=rows)

    def _append_jsonl(self, rows: list[dict]) -> None:
        p = Path(self.cfg.out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        blob = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        with p.open("a", encoding="utf-8") as f:                # one write per document -> no torn lines
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())

    async def _dbp_items(self):
        if self.dbp_source is None:
            from dbp_documents import DBPDocumentSource
            self.dbp_source = DBPDocumentSource(self.cfg.dbp_documents)
        async for doc in self.dbp_source.provided_items():
            yield Item(doc)
        async for doc in self.dbp_source.items(self.fx):
            yield Item(doc)
        ev("DBP inventory", json.dumps(self.dbp_source.summary(), ensure_ascii=False))

    # ---- source: RSS ----------------------------------------------------------------------------
    async def _rss_items(self, st: Counter) -> AsyncIterator[Item]:
        import feedparser
        cfg, fx = self.cfg, self.fx
        seen_now: set[str] = set()
        for feed in cfg.feeds:
            name, url = feed.get("name", feed["url"]), feed["url"]
            if not feed.get("enabled", True) or time.time() < self.db.feed_next_try(name):
                continue
            if self.stop_evt.is_set():
                return
            base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
            if not await fx.allowed(url):
                _, optout, _ = await fx._load_robots(base)
                why = "ai_optout" if optout else "robots_disallow"
                self.db.feed_fail(name, why, 12 * 3600)
                ev("Skipped", f"feed {name}: {why} (re-check in 12 h)", logging.WARNING)
                st["feed_errors"] += 1
                continue
            r = await fx.get(url, allow_error_body=True)
            parsed = feedparser.parse(r.content) if r is not None else None
            if parsed is None or (parsed.bozo and not parsed.entries):
                fails = self.db.feed_fail(name, "fetch/parse error", min(6 * 3600, cfg.interval_min * 60 * 2 ** self._fails(name)))
                ev("Error", f"feed {name} unreachable or invalid ({fails} in a row) - {url}", logging.WARNING)
                st["feed_errors"] += 1
                continue
            self.db.feed_ok(name)
            new = 0
            cutoff = datetime.now(timezone.utc) - timedelta(days=cfg.max_age_days)
            for e in parsed.entries:
                link = canonical_url(e.get("link", "")) if e.get("link") else ""
                if not link or link in seen_now:
                    continue
                seen_now.add(link)
                if self.db.url_row(link):
                    st["skipped_seen"] += 1
                    continue
                pub = ""
                if e.get("published_parsed"):
                    pdt = datetime(*e.published_parsed[:6], tzinfo=timezone.utc)
                    if pdt < cutoff:
                        continue
                    pub = pdt.strftime("%Y-%m-%d")
                title = (e.get("title") or "").strip()
                cat = feed.get("category", "")
                m = P.RSSCollector.DATELINE_TITLE_RE.match(title)
                if m:
                    cat, title = cat or m.group(1), m.group(2)
                if not cat and e.get("tags"):
                    cat = e.tags[0].get("term", "")
                body = (e.get("content") or [{}])[0].get("value") or e.get("summary", "")
                self.db.enqueue_rss({"url":link,"title":title,"body":body,"published":pub,
                                     "source_name":name,"category_hint":cat,"body_selector":feed.get("body_selector", "")})
                new += 1
            ev("Feed", f"{name}: {len(parsed.entries)} entries, {new} discovered")
        for pending in self.db.pending_rss():
            if self.stop_evt.is_set():
                return
            link = pending["url"]
            if self.db.url_row(link):
                self.db.ack_rss(link)
                continue
            text = P.html_to_text(pending["body"])
            if len(text.split()) < cfg.fetch_full_below_words:
                page = await fx.get(link)
                if page is None:
                    st["fetch_errors"] += 1
                    continue  # remains durable even if the item disappears from the feed
                full = P.html_to_text(page.text, body_selector=pending["body_selector"])
                if len(full.split()) > len(text.split()):
                    text = full
            yield Item(P.RawDoc(url=link, title=pending["title"], text=text, published=pending["published"],
                                source_type="rss", source_name=pending["source_name"], category_hint=pending["category_hint"]))

    def _fails(self, name: str) -> int:
        r = self.db._q("SELECT fails FROM feed_health WHERE name=?", (name,))
        return min(5, r[0][0] if r else 0)

    # ---- source: Wikipedia recent changes --------------------------------------------------------
    async def _wiki_items(self, st: Counter) -> AsyncIterator[Item]:
        w = self.cfg.wikipedia
        if not w.get("enabled", True) or time.time() < self.db.feed_next_try("wikipedia"):
            return
        fx, api = self.fx, w["api"]
        cursor = self.db.meta_get("wiki_rc_cursor") or (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        changes: dict[str, dict] = {}
        params = {"action": "query", "format": "json", "formatversion": 2, "list": "recentchanges",
                  "rcnamespace": 0, "rctype": "new|edit", "rcprop": "title|ids|timestamp|sizes",
                  "rcshow": "!bot|!redirect", "rclimit": 500, "rcdir": "newer", "rcstart": cursor}
        newest = cursor
        try:
            for _ in range(10):                                       # pagination guard
                r = await fx.get(api, params=params, check_robots=False)
                if r is None:
                    raise RuntimeError("recentchanges request failed")
                data = r.json()
                if "error" in data:
                    raise RuntimeError(str(data["error"])[:150])
                for c in data.get("query", {}).get("recentchanges", []):
                    newest = max(newest, c["timestamp"])
                    if c.get("newlen", 0) >= w.get("min_bytes", 1200):
                        prev = changes.get(c["title"])
                        if not prev or c["revid"] > prev["revid"]:
                            changes[c["title"]] = c
                if "continue" not in data:
                    break
                params.update(data["continue"])
        except Exception as e:
            fails = self.db.feed_fail("wikipedia", str(e), min(3600, 300 * 2 ** self._fails("wikipedia")))
            ev("Error", f"wikipedia recentchanges failed ({fails} in a row): {e}", logging.WARNING)
            st["feed_errors"] += 1
            return
        self.db.feed_ok("wikipedia")
        self.db.enqueue_wiki(changes, newest)
        todo = []
        for title, url, revision in self.db.pending_wiki():
            row = self.db.url_row(url)
            if row and row["status"] in ("indexed", "rejected") and row["revid"] >= revision:
                self.db.ack_wiki(url, revision)
                st["skipped_seen"] += 1
                continue
            todo.append((title, url, revision))
        ev("Feed", f"wikipedia: {len(todo)} pending revisions")
        for title, url, revid in todo[: w.get("max_per_cycle", 60)]:
            if self.stop_evt.is_set():
                return
            r = await fx.get(api, check_robots=False, params={            # full text: ONE title per request
                "action": "query", "format": "json", "formatversion": 2, "prop": "extracts",
                "explaintext": 1, "exsectionformat": "wiki", "redirects": 1, "titles": title})
            pages = (r.json().get("query", {}).get("pages", []) if r is not None else [])
            text = (pages[0].get("extract") or "") if pages and not pages[0].get("missing") else ""
            if not text:
                st["fetch_errors"] += 1
                continue
            yield Item(P.RawDoc(url=url, title=title, text=text, published=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                                source_type="wikipedia", source_name="ms.wikipedia.org", category_hint=""), revid=revid)

    # ---- metrics ---------------------------------------------------------------------------------
    def _write_metrics(self, st: Optional[Counter] = None, filtered: Optional[Counter] = None) -> None:
        try:
            p = Path(self.cfg.metrics_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            payload = {"updated": now_iso(), "cycles": self.cycle_no, "lifetime": dict(self.totals),
                       "last_cycle": dict(st or {}), "last_cycle_filtered": dict(filtered or {}),
                       "db": self.db.counts() if self.db else {}}
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            os.replace(tmp, p)
        except Exception as e:                                       # metrics must never break the crawler
            log.debug("metrics write failed: %s", e)


# ════════════════════════════════════════════════════════════════════════════
# CLI
# ════════════════════════════════════════════════════════════════════════════
def setup_logging(path: str, verbose: bool) -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    for h in list(root.handlers):
        root.removeHandler(h)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(sh)
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(path, maxBytes=10_000_000, backupCount=5, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    for noisy in ("httpx", "httpcore", "urllib3", "sentence_transformers", "chromadb"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def backfill_chroma(cfg: DaemonConfig) -> None:
    """Idempotently (re)index the whole JSONL into Chroma (ids are stable, so this is an upsert)."""
    idx = ChromaIndexer(cfg)
    by_doc: dict[str, list[dict]] = {}
    for line in Path(cfg.out_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            by_doc.setdefault(r["metadata"]["doc_id"], []).append(r)
    n = 0
    for i, (doc_id, rows) in enumerate(by_doc.items(), 1):
        latest = max(r["metadata"]["scraped_at_epoch"] for r in rows)
        rows = [r for r in rows if r["metadata"]["scraped_at_epoch"] == latest]        # newest version only
        n += idx.upsert(doc_id, rows)
        if i % 50 == 0:
            ev("Indexed", f"backfill {i}/{len(by_doc)} documents, {n} chunks")
    ev("Indexed", f"backfill complete: {n} chunks, collection now has {idx.count()} items")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="crawler_config.json")
    ap.add_argument("--init-config", action="store_true", help="write a default config file and exit")
    ap.add_argument("--once", action="store_true", help="run a single cycle and exit")
    ap.add_argument("--interval-min", type=float, help="override polling interval (minutes)")
    ap.add_argument("--chroma", action="store_true", help="also index into ChromaDB")
    ap.add_argument("--backfill-chroma", action="store_true", help="index the existing JSONL into Chroma and exit")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)

    if a.init_config:
        if Path(a.config).exists():
            print(f"{a.config} already exists - not overwritten")
        else:
            Path(a.config).write_text(DaemonConfig().to_json(), encoding="utf-8")
            print(f"wrote {a.config}")
        return 0
    cfg = DaemonConfig.load(a.config)
    if a.interval_min:
        cfg.interval_min = a.interval_min
    if a.chroma:
        cfg.chroma_enable = True
    setup_logging(cfg.log_path, a.verbose)
    if a.backfill_chroma:
        backfill_chroma(cfg)
        return 0
    daemon = CrawlerDaemon(cfg, a.config)
    # CLI overrides must survive the per-cycle config reload
    orig_load = DaemonConfig.load

    def load_with_overrides(path: str) -> DaemonConfig:
        c = orig_load(path)
        if a.interval_min:
            c.interval_min = a.interval_min
        c.chroma_enable = c.chroma_enable or a.chroma
        return c
    DaemonConfig.load = staticmethod(load_with_overrides)       # type: ignore[assignment]
    try:
        asyncio.run(daemon.run(once=a.once))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
