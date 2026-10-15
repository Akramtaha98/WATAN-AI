#!/usr/bin/env python3
"""
Scrape Q&A from DBP PrPM Khidmat Nasihat -> Unsloth-ready JSONL.

Install : pip install httpx beautifulsoup4 lxml
          (optional JS rendering: pip install playwright && playwright install chromium)

Step 1  Inspect the portal (saves probe.html, lists forms / pagination / detected Q&A):
          python scripts/datasets/scrape_dbp.py probe
Step 2  Scrape:
          python scripts/datasets/scrape_dbp.py scrape --max-pages 500
        Page number in URL?   --page-param page      (-> ?page=1,2,3 ...)
        Entries on sub-pages? --detail-pattern "/Khidmat.*/\\d+"
        Site needs JS?        --render
        POST/ViewState site?  use --render (clicks the "next" link in a real browser)

Output : dbp_scraped_dataset.jsonl  (resumable: re-running skips what is already saved)
"""
import argparse
import hashlib
import json
import logging
import random
import re
import sys
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

START_URL = "https://kndbp.dbp.gov.my/soalanlazim/nb_soalan_lazim.aspx"
OUT_DEFAULT = "dbp_scraped_dataset.jsonl"
SYSTEM_PROMPT = ("Anda ialah WARISAN, pembantu bahasa Melayu berautoriti yang mematuhi "
                 "sepenuhnya piawaian Tatabahasa Dewan dan Kamus Dewan (DBP).")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
]
NEXT_TEXTS = {"seterusnya", "next", "»", "›", ">", "laman seterusnya", "next page"}

log = logging.getLogger("dbp")


# --------------------------------------------------------------------------- fetching
class Fetcher:
    """GET with UA rotation, polite random delay, retries + backoff, robots.txt."""

    def __init__(self, delay=(1.5, 3.5), retries=5, timeout=30, render=False, respect_robots=True):
        self.delay, self.retries, self.render = delay, retries, render
        self.client = httpx.Client(timeout=timeout, follow_redirects=True,
                                   headers={"Accept-Language": "ms-MY,ms;q=0.9,en;q=0.8"})
        self.robots = None
        if respect_robots:
            try:
                rp = urllib.robotparser.RobotFileParser()
                rp.set_url(urljoin(START_URL, "/robots.txt"))
                rp.read()
                self.robots = rp
            except Exception as e:  # robots unreachable -> continue politely
                log.warning("robots.txt not readable (%s); continuing", e)
        self._pw = self._browser = self._page = None
        self._last = 0.0

    def allowed(self, url):
        return self.robots is None or self.robots.can_fetch("*", url)

    def _sleep(self):
        wait = random.uniform(*self.delay) - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()

    def get(self, url, params=None):
        if not self.allowed(url):
            log.error("Blocked by robots.txt: %s (use --ignore-robots only if you have permission)", url)
            return None
        if self.render:
            return self._get_rendered(url)
        for attempt in range(1, self.retries + 1):
            self._sleep()
            try:
                r = self.client.get(url, params=params, headers={"User-Agent": random.choice(USER_AGENTS)})
                if r.status_code == 200:
                    return r.text
                if r.status_code in (429, 500, 502, 503, 504):
                    ra = r.headers.get("Retry-After")
                    back = float(ra) if ra and ra.isdigit() else min(60, 2 ** attempt + random.random())
                    log.warning("HTTP %s on %s (try %d/%d) - sleeping %.1fs", r.status_code, url, attempt, self.retries, back)
                    time.sleep(back)
                    continue
                log.error("HTTP %s on %s - giving up", r.status_code, url)
                return None
            except (httpx.TimeoutException, httpx.TransportError) as e:
                back = min(60, 2 ** attempt + random.random())
                log.warning("%s on %s (try %d/%d) - sleeping %.1fs", type(e).__name__, url, attempt, self.retries, back)
                time.sleep(back)
        return None

    # -- optional Playwright mode (JS-rendered pages, POST pagination)
    def _ensure_browser(self):
        if self._page:
            return
        from playwright.sync_api import sync_playwright  # lazy import
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)
        ctx = self._browser.new_context(user_agent=random.choice(USER_AGENTS), locale="ms-MY")
        self._page = ctx.new_page()

    def _get_rendered(self, url):
        self._ensure_browser()
        self._sleep()
        try:
            self._page.goto(url, wait_until="networkidle", timeout=60000)
            return self._page.content()
        except Exception as e:
            log.error("render failed %s: %s", url, e)
            return None

    def click_next_rendered(self):
        """Click a 'next' control in the live browser; return new HTML or None."""
        self._ensure_browser()
        for txt in ("Seterusnya", "Next", "»", "›", ">"):
            loc = self._page.get_by_role("link", name=txt, exact=True)
            if loc.count() and loc.first.is_enabled():
                self._sleep()
                try:
                    loc.first.click()
                    self._page.wait_for_load_state("networkidle", timeout=60000)
                    return self._page.content()
                except Exception as e:
                    log.warning("click next failed: %s", e)
                    return None
        return None

    def close(self):
        self.client.close()
        if self._browser:
            self._browser.close()
            self._pw.stop()


# --------------------------------------------------------------------------- parsing
WS = re.compile(r"[ \t\r\f\v ]+")
QA_RE = re.compile(r"(?:^|\n)\s*(?:Soalan|Pertanyaan)\s*[:：]?\s*(.*?)\n\s*Jawapan\s*[:：]?\s*(.*)", re.S | re.I)
TAG_RE = re.compile(r"(?:^|\n)\s*(?:Kategori|Tag|Topik|Bidang)\s*[:：]\s*([^\n]+)", re.I)


def clean(text):
    text = WS.sub(" ", text)
    text = re.sub(r"\s*\n\s*", "\n", text).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def _has_qa(tag):
    t = tag.get_text(" ", strip=True).lower()
    return "soalan" in t and "jawapan" in t


def find_blocks(soup):
    """Innermost elements that contain both a 'Soalan' and a 'Jawapan' label."""
    cands = [t for t in soup.find_all(["article", "li", "tr", "section", "div", "td", "dl", "table"]) if _has_qa(t)]
    inner = [t for t in cands if not any(c is not t and _has_qa(c) for c in t.find_all(True, recursive=True))]
    return inner


def parse_block(block):
    text = block.get_text("\n", strip=True)
    m = QA_RE.search(text)
    if not m:
        return None
    q, a = m.group(1), m.group(2)
    # cut trailing metadata lines out of the answer, and pull the tag
    tag = None
    tm = TAG_RE.search(text)
    if tm:
        tag = tm.group(1).strip()
        a = TAG_RE.sub("", a)
        q = TAG_RE.sub("", q)
    if not tag:
        badge = block.select_one(".badge, .label, .tag, .kategori, .category, [class*=kategori], [class*=tag]")
        if badge:
            tag = badge.get_text(" ", strip=True)
    q, a = clean(q), clean(a)
    if len(q) < 10 or len(a) < 15:
        return None
    return {"question": q, "answer": a, "tag": clean(tag) if tag else "Umum"}


def _hdr(t):
    return re.sub(r"\s+", " ", t).strip().lower()


def _cell_text(cell):
    """<br> -> newline; join text nodes WITHOUT separators (the portal wraps words in empty <strong> tags)."""
    for br in cell.find_all("br"):
        br.replace_with("\n")
    return clean(cell.get_text(""))


def parse_table(soup):
    """Grid layout (ASP.NET GridView): header row with Soalan / Jawapan / Klasifikasi columns."""
    items = []
    for table in soup.find_all("table"):
        found = None
        for tr in table.find_all("tr"):
            if tr.find_parent("table") is not table:       # skip rows of nested tables
                continue
            names = [_hdr(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"], recursive=False)]
            if "soalan" in names and "jawapan" in names:
                found = (tr, names)
                break
        if not found:
            continue
        tr0, names = found
        qi, ai = names.index("soalan"), names.index("jawapan")
        ti = next((i for i, n in enumerate(names) if n.startswith("klasifikasi") or n in ("kategori", "tag")), None)
        for tr in tr0.find_all_next("tr"):                  # header may be in <thead>, rows in <tbody>
            if tr.find_parent("table") is not table:
                continue
            cells = tr.find_all(["td", "th"], recursive=False)
            if len(cells) <= max(qi, ai) or tr.find("th"):
                continue                                   # pager / footer / repeated header row
            q = _cell_text(cells[qi])
            a = _cell_text(cells[ai])
            if len(q) < 10 or len(a) < 15:
                continue
            tag = clean(cells[ti].get_text(" ", strip=True)) if ti is not None and len(cells) > ti else ""
            items.append({"question": q, "answer": a, "tag": tag or "Umum"})
    return items


def parse_page(html):
    soup = BeautifulSoup(html, "lxml")
    items = parse_table(soup)
    if not items:
        items = [x for x in (parse_block(b) for b in find_blocks(soup)) if x]
    return soup, items


def next_url(soup, base, page_param, current_page):
    a = soup.select_one("a[rel=next]")
    if not a:
        for link in soup.find_all("a", href=True):
            if link.get_text(" ", strip=True).lower() in NEXT_TEXTS and not link["href"].startswith(("#", "javascript")):
                a = link
                break
    if a:
        return urljoin(base, a["href"])
    if page_param:
        u = urlparse(base)
        q = dict(parse_qsl(u.query))
        q[page_param] = str(current_page + 1)
        return urlunparse(u._replace(query=urlencode(q)))
    return None


def to_record(item):
    tag, ans = item["tag"], item["answer"]
    think = (f"<think>\nBerdasarkan rujukan DBP bagi kategori {tag}, jawapan yang tepat "
             f"disahihkan seperti berikut:\n</think>\n{ans}")
    return {"messages": [{"role": "system", "content": SYSTEM_PROMPT},
                         {"role": "user", "content": item["question"]},
                         {"role": "assistant", "content": think}]}


def digest(item):
    return hashlib.sha1((item["question"] + "\x00" + item["answer"]).encode()).hexdigest()


# --------------------------------------------------------------------------- commands
def cmd_probe(a, f):
    html = f.get(a.url)
    if not html:
        sys.exit("Could not fetch the page.")
    Path("probe.html").write_text(html, encoding="utf-8")
    soup, items = parse_page(html)
    print(f"title        : {soup.title.get_text(strip=True) if soup.title else '-'}")
    print(f"html bytes   : {len(html)}  (saved to probe.html)")
    print(f"Q&A detected : {len(items)}")
    for i, it in enumerate(items[:3], 1):
        print(f"  [{i}] tag={it['tag']!r}\n      Q: {it['question'][:120]!r}\n      A: {it['answer'][:120]!r}")
    print("\nforms:")
    for fm in soup.find_all("form"):
        fields = [(i.get('name'), i.get('type', i.name)) for i in fm.find_all(["input", "select", "textarea"]) if i.get("name")]
        print(f"  {fm.get('method', 'GET').upper()} {fm.get('action')}  fields={fields}")
    print("\npagination candidates:")
    for link in soup.select("a[rel=next], .pagination a, ul.pager a, nav a"):
        print(f"  {link.get_text(' ', strip=True)!r:20} -> {link.get('href')}")
    print("\nnext url guess:", next_url(soup, a.url, a.page_param, 1))
    if not items:
        print("\nNo Q&A on this page. Typical causes: results appear only after a search (check forms),\n"
              "entries are on detail pages (use --detail-pattern), or JS rendering is needed (use --render).")


def cmd_scrape(a, f):
    out = Path(a.out)
    seen = set()
    if out.exists():
        for line in out.open(encoding="utf-8"):
            try:
                m = json.loads(line)["messages"]
                q = m[1]["content"]
                ans = m[2]["content"].split("</think>\n", 1)[-1]
                seen.add(digest({"question": q, "answer": ans}))
            except Exception:
                pass
        log.info("Resuming: %d records already in %s", len(seen), out)

    visited, saved = set(), 0
    url, page_no = a.url, a.start_page
    detail_re = re.compile(a.detail_pattern) if a.detail_pattern else None
    if a.page_param and page_no > 1:
        u = urlparse(url); q = dict(parse_qsl(u.query)); q[a.page_param] = str(page_no)
        url = urlunparse(u._replace(query=urlencode(q)))
    html = f.get(url)

    with out.open("a", encoding="utf-8") as fh:
        def save(items):
            nonlocal saved
            n = 0
            for it in items:
                d = digest(it)
                if d in seen:
                    continue
                seen.add(d)
                fh.write(json.dumps(to_record(it), ensure_ascii=False) + "\n")
                n += 1
            fh.flush()
            saved += n
            return n

        empty_streak = 0
        for _ in range(a.max_pages):
            if not html:
                break
            visited.add(url)
            soup, items = parse_page(html)
            new = save(items)
            if detail_re:
                links = {urljoin(url, l["href"]) for l in soup.find_all("a", href=True) if detail_re.search(l["href"])}
                for dl in sorted(links - visited):
                    visited.add(dl)
                    dh = f.get(dl)
                    if dh:
                        new += save(parse_page(dh)[1])
            log.info("page %d: %d on page, %d new (total saved %d) %s", page_no, len(items), new, saved, url)
            empty_streak = empty_streak + 1 if new == 0 else 0
            if empty_streak >= 2:
                log.info("Two pages without new data - stopping.")
                break
            nxt = next_url(soup, url, a.page_param, page_no)
            if f.render and not nxt:
                html = f.click_next_rendered()
                url = url  # same URL in POST/JS pagination
                if not html:
                    break
            elif nxt and nxt not in visited:
                url, html = nxt, f.get(nxt)
            else:
                log.info("No further page found.")
                break
            page_no += 1
    log.info("Done. %d new records -> %s", saved, out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["probe", "scrape"])
    p.add_argument("--url", default=START_URL)
    p.add_argument("--out", default=OUT_DEFAULT)
    p.add_argument("--max-pages", type=int, default=1000)
    p.add_argument("--start-page", type=int, default=1)
    p.add_argument("--page-param", help="query parameter holding the page number, e.g. page")
    p.add_argument("--detail-pattern", help="regex of hrefs that lead to individual Q&A pages")
    p.add_argument("--min-delay", type=float, default=1.5)
    p.add_argument("--max-delay", type=float, default=3.5)
    p.add_argument("--render", action="store_true", help="use Playwright (JS / POST pagination)")
    p.add_argument("--ignore-robots", action="store_true")
    a = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    f = Fetcher(delay=(a.min_delay, a.max_delay), render=a.render, respect_robots=not a.ignore_robots)
    try:
        {"probe": cmd_probe, "scrape": cmd_scrape}[a.command](a, f)
    except KeyboardInterrupt:
        log.info("Interrupted - progress is saved; re-run to resume.")
    finally:
        f.close()


if __name__ == "__main__":
    main()
