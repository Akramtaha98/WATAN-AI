"""Resumable inventory of public DBP HTML, PDF and DOCX documents.

Discovery is bounded per cycle, never claims complete coverage, and uses the
crawler's existing robots-aware fetcher. JSONL export is separate from Chroma
persistence; API/CPU indexing ownership is controlled by a shared lease.
"""
from __future__ import annotations
import asyncio, hashlib, io, re, sqlite3, time
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, quote
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
import malay_rag_pipeline as P


def allowed_dbp_url(value: str) -> bool:
    try:
        u=urlsplit(value);h=(u.hostname or '').lower()
        return (u.scheme=='https' and not u.username and not u.password
                and u.port in (None,443) and (h=='dbp.gov.my' or h.endswith('.dbp.gov.my') or h=='jendeladbp.my' or h.endswith('.jendeladbp.my'))
                and not re.search(r'/wp-admin|/wp-login|/wp-json|/cart|/checkout',u.path,re.I))
    except ValueError:return False


def document_text(data: bytes, content_type: str, url: str) -> tuple[str,str]:
    suffix=urlsplit(url).path.lower()
    if content_type.startswith('text/plain') or suffix.endswith(('.txt','.md')):
        return Path(suffix).name,data.decode('utf-8-sig',errors='replace')
    if suffix.endswith('.pdf') or 'application/pdf' in content_type:
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(data))
        if reader.is_encrypted:raise ValueError('encrypted_pdf')
        if len(reader.pages)>500:raise ValueError('pdf_page_limit')
        text='\n\n'.join(page.extract_text() or '' for page in reader.pages)
        if len(text.strip())<40:raise ValueError('ocr_required')
        return Path(suffix).name,text
    if suffix.endswith('.docx') or 'wordprocessingml' in content_type:
        import zipfile
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist())>100_000_000:raise ValueError('docx_expansion_limit')
        from docx import Document
        doc=Document(io.BytesIO(data))
        return Path(suffix).name,'\n\n'.join([p.text for p in doc.paragraphs]+[' | '.join(c.text for c in row.cells) for t in doc.tables for row in t.rows])
    if not ('html' in content_type or suffix.endswith(('.html','.htm','.aspx')) or suffix.endswith('/') or not Path(suffix).suffix):
        raise ValueError('unsupported_document_type')
    soup=BeautifulSoup(data,'lxml')
    if soup.select_one('._3d-flip-book'):
        raise ValueError('embedded_document_not_resolved')
    title=soup.title.get_text(' ',strip=True) if soup.title else url
    # Preserve official advice separately from the question, including short replies.
    pairs=[]
    for table in soup.find_all('table'):
        header=[c.get_text(' ',strip=True).casefold() for c in table.select('tr th')]
        if not any('soalan' in h for h in header) or not any('jawapan' in h for h in header):continue
        for row in table.find_all('tr'):
            cells=row.find_all('td',recursive=False)
            if len(cells)>=2:
                q,a=[c.get_text(' ',strip=True) for c in cells[:2]]
                if q and a:pairs.append('Soalan: '+q+'\nJawapan: '+a)
    if pairs:return title,'\n\n'.join(dict.fromkeys(pairs))
    return title,P.html_to_text(data.decode('utf-8',errors='replace'),body_selector='article, main, .entry-content')


class DBPDocumentSource:
    def __init__(self, config: dict):
        self.cfg=config
        path=Path(config['inventory_path']);path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(str(path))
        self.db.execute('CREATE TABLE IF NOT EXISTS documents(url TEXT PRIMARY KEY,status TEXT NOT NULL DEFAULT "pending",attempts INTEGER DEFAULT 0,next_try REAL DEFAULT 0,updated REAL DEFAULT 0,detail TEXT DEFAULT "",chunks INTEGER DEFAULT 0)')
        self.db.execute('CREATE TABLE IF NOT EXISTS provided_files(url TEXT PRIMARY KEY,path TEXT,sha256 TEXT)')
        self.db.commit()
        self.enqueue(config.get('seeds',[]))

    def enqueue(self, urls):
        maximum=int(self.cfg.get('max_inventory',10000))
        count=self.db.execute('SELECT count(*) FROM documents').fetchone()[0]
        for url in urls:
            if count>=maximum:break
            if not allowed_dbp_url(url):continue
            u=urlsplit(url);url=urlunsplit((u.scheme,u.netloc,u.path,u.query,''))
            if re.search(r'wp-sitemap-(?:users|taxonomies)',url,re.I):continue
            if re.search(r'\.(?:png|jpe?g|gif|svg|css|js|mp[34]|zip|woff2?|ttf)(?:$|\?)',url,re.I):continue
            cur=self.db.execute('INSERT OR IGNORE INTO documents(url) VALUES(?)',(url,));count+=cur.rowcount
        self.db.commit()

    def mark(self,url,status,detail='',chunks=0):
        self.db.execute('UPDATE documents SET status=?,detail=?,chunks=?,updated=? WHERE url=?',(status,str(detail)[:500],chunks,time.time(),url));self.db.commit()

    def fail(self,url,reason):
        self.db.execute('UPDATE documents SET status="retry",attempts=attempts+1,next_try=?,detail=? WHERE url=?',(time.time()+3600,str(reason)[:500],url));self.db.commit()

    def summary(self):
        return dict(self.db.execute('SELECT status,count(*) FROM documents GROUP BY status').fetchall())

    async def provided_items(self):
        directory=self.cfg.get('provided_directory')
        if not directory:return
        root=Path(directory).resolve()
        if not root.is_dir():return
        exported=0
        for path in root.rglob('*'):
            if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):continue
            if path.suffix.lower() not in {'.pdf','.docx','.txt','.md','.html','.htm'}:continue
            if path.stat().st_size>int(self.cfg.get('max_bytes',20_000_000)):continue
            data=await asyncio.to_thread(path.read_bytes)
            digest=hashlib.sha256(data).hexdigest()
            url='provided://dbp/'+quote(str(path.relative_to(root)))
            old=self.db.execute('SELECT sha256 FROM provided_files WHERE url=?',(url,)).fetchone()
            if old is None or old[0]!=digest:
                self.db.execute('INSERT OR REPLACE INTO provided_files VALUES(?,?,?)',(url,str(path),digest))
                self.db.execute('INSERT OR REPLACE INTO documents(url,status) VALUES(?,"pending")',(url,));self.db.commit()
            state=self.db.execute('SELECT status,next_try FROM documents WHERE url=?',(url,)).fetchone()
            if state[0] not in {'pending','retry','fetched'} or state[1]>time.time():continue
            try:
                content_type='text/plain' if path.suffix.lower() in {'.txt','.md'} else 'text/html'
                title,text=await asyncio.to_thread(document_text,data,content_type,url)
                self.mark(url,'fetched')
                yield P.RawDoc(url=url,title=path.stem,text=text,published='',source_type='dbp_provided',source_name='User-provided DBP document',category_hint='bahasa')
                exported+=1
                if exported>=int(self.cfg.get('max_documents_per_cycle',8)):return
            except Exception as exc:
                self.mark(url,'needs_review',str(exc))

    async def items(self,fetcher):
        # Rediscover sitemap URLs daily; ordinary pages are refreshed on a longer TTL.
        self.db.execute('UPDATE documents SET status="pending" WHERE status IN ("exported","discovered") AND updated<?',(time.time()-86400*int(self.cfg.get('refresh_days',7)),));self.db.commit()
        cap=int(self.cfg.get('max_documents_per_cycle',8));documents=0;examined=0
        while documents<cap and examined<cap*4:
            row=self.db.execute('''SELECT url FROM documents WHERE url LIKE 'https://%' AND status IN ("pending","retry","fetched") AND next_try<=? ORDER BY CASE WHEN url LIKE '%.xml' THEN 0 WHEN url LIKE '%prpm.dbp.gov.my/Cari1%' THEN 1 WHEN url LIKE '%.pdf' THEN 2 ELSE 3 END,updated,url LIMIT 1''',(time.time(),)).fetchone()
            if not row:break
            url=row[0];examined+=1
            try:
                if hasattr(fetcher, 'allowed') and not await fetcher.allowed(url):
                    self.mark(url,'blocked','robots_or_AI_optout')
                    continue
                response=await fetcher.get(url)
                if response is None:self.fail(url,'robots_or_fetch_failure');continue
                if not allowed_dbp_url(str(response.url)):self.fail(url,'redirect_outside_dbp');continue
                if len(response.content)>int(self.cfg.get('max_bytes',20_000_000)):
                    self.mark(url,'rejected','document_size_limit');continue
                content_type=response.headers.get('content-type','').lower()
                if 'xml' in content_type or urlsplit(url).path.endswith('.xml'):
                    xml=ET.fromstring(response.content.lstrip(b'\xef\xbb\xbf \t\r\n'))
                    self.enqueue([el.text.strip() for el in xml.iter() if el.tag.rsplit('}',1)[-1]=='loc' and el.text])
                    self.mark(url,'discovered','sitemap');continue
                if 'html' in content_type:
                    soup=BeautifulSoup(response.content,'lxml')
                    self.enqueue([urljoin(url,a['href']) for a in soup.select('a[href]')[:500]])
                    self.enqueue([urljoin(url,el.get('data-pdf') or el.get('src')) for el in soup.select('[data-pdf],iframe[src]') if el.get('data-pdf') or el.get('src')])
                title,text=await asyncio.to_thread(document_text,response.content,content_type,url)
                if not text.strip():self.mark(url,'rejected','no_extractable_text');continue
                self.mark(url,'fetched')
                documents+=1
                yield P.RawDoc(url=url,title=title,text=text,published='',source_type='dbp_document',source_name='DBP public documents',category_hint='bahasa')
            except Exception as exc:
                if str(exc) in {"ocr_required","encrypted_pdf","pdf_page_limit","docx_expansion_limit","unsupported_document_type","embedded_document_not_resolved"}:
                    self.mark(url,"needs_review",str(exc))
                else:
                    self.fail(url,str(exc))

    def close(self):self.db.close()
