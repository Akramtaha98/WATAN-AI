"""Bounded on-demand reading of public, server-allowlisted publishers.

Connections pin a DNS-validated public IP while retaining TLS hostname checks.
Robots restrictions and redirects are checked per destination; no credentials,
proxies, arbitrary user hosts or generated text are sent to source publishers.
"""
from __future__ import annotations
import asyncio,gzip,http.client,io,ipaddress,re,socket,ssl,time,urllib.robotparser,threading
from urllib.parse import urlsplit,urlunsplit,urljoin
from bs4 import BeautifulSoup

UA='WatanResearchBot/1.0'
MAX_BYTES=20_000_000


def allowed_url(url: str) -> bool:
    try:
        u=urlsplit(url);h=(u.hostname or '').lower().rstrip('.')
        from api.source_policy import wikipedia_article_url
        if h=='ms.wikipedia.org' and u.path!='/robots.txt' and not wikipedia_article_url(url):return False
        return (u.scheme=='https' and not u.username and not u.password and u.port in (None,443)
            and (h.endswith('.gov.my') or h=='gov.my' or h.endswith('.ukm.my') or h=='ukm.my'
                 or h.endswith('.jendeladbp.my') or h=='jendeladbp.my'
                 or h in {'ms.wikipedia.org','bernama.com','www.bernama.com','astroawani.com','www.astroawani.com','utusan.com.my','www.utusan.com.my'})
            and not re.search(r'/wp-admin|/wp-login|/cart|/checkout',u.path,re.I))
    except (TypeError,ValueError):return False


def public_addresses(host: str) -> list[str]:
    addresses=list(dict.fromkeys(row[4][0] for row in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)))
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError('Non-public source destination')
    return addresses


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host: str,address: str):
        super().__init__(host,443,timeout=5,context=ssl.create_default_context())
        self.address=address
    def connect(self):
        raw=socket.create_connection((self.address,443),timeout=self.timeout)
        try:self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        except BaseException:raw.close();raise


def request(url: str) -> tuple[int,dict[str,str],bytes]:
    if not allowed_url(url):raise ValueError('Publisher not registered')
    u=urlsplit(url);host=u.hostname or '';addresses=public_addresses(host)
    connection=PinnedHTTPS(host,addresses[0])
    def abort():
        if connection.sock:
            try:connection.sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
        connection.close()
    timer=threading.Timer(7,abort);timer.daemon=True;timer.start()
    try:
        path=urlunsplit(('','',u.path or '/',u.query,''))
        connection.request('GET',path,headers={'User-Agent':UA,'Accept-Encoding':'identity','Accept':'text/html,application/pdf,text/plain'})
        response=connection.getresponse();headers={k.lower():v for k,v in response.getheaders()}
        length=headers.get('content-length','')
        if length.isdigit() and int(length)>MAX_BYTES:raise ValueError('Oversized source')
        body=response.read(MAX_BYTES+1)
        if len(body)>MAX_BYTES:raise ValueError('Oversized source')
        if headers.get('content-encoding','').lower()=='gzip':
            with gzip.GzipFile(fileobj=io.BytesIO(body)) as stream:body=stream.read(MAX_BYTES+1)
            if len(body)>MAX_BYTES:raise ValueError('Expanded source limit')
        return response.status,headers,body
    finally:timer.cancel();connection.close()


def extract(data: bytes,content_type: str,url: str) -> tuple[str,str]:
    if 'application/pdf' in content_type or urlsplit(url).path.casefold().endswith('.pdf'):
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages)>500:raise ValueError('Unsupported PDF')
        # Selected initial pages, never claim to have read a whole long volume.
        return urlsplit(url).path.rsplit('/',1)[-1], '\n\n'.join((p.extract_text() or '')[:20000] for p in list(reader.pages)[:12])[:150000]
    if 'html' not in content_type and 'text/plain' not in content_type:raise ValueError('Unsupported source type')
    if 'text/plain' in content_type:return url,data.decode('utf-8',errors='replace')[:150000]
    soup=BeautifulSoup(data,'html.parser')
    title=soup.title.get_text(' ',strip=True) if soup.title else url
    for node in soup.select('script,style,nav,footer,header,aside,form,iframe,noscript'):node.decompose()
    if (urlsplit(url).hostname or '').startswith('prpm.'):
        answers=[]
        for table in soup.find_all('table'):
            headers=[h.get_text(' ',strip=True).casefold() for h in table.find_all('th')]
            if not any('soalan' in h for h in headers) or not any('jawapan' in h for h in headers):continue
            for row in table.find_all('tr'):
                cells=row.find_all('td',recursive=False)
                if len(cells)>=2:answers.append(cells[1].get_text(' ',strip=True))
        if answers:return title,'\n'.join(answers)[:150000]
    article=soup.select_one('.entry-content, article, .mw-parser-output, main') or soup.body or soup
    paragraphs=[n.get_text(' ',strip=True) for n in article.select('h1,h2,h3,p,li,td')]
    return title,'\n'.join(dict.fromkeys(p for p in paragraphs if p))[:150000]


def relevant_excerpt(text: str,query: str,limit: int=10000) -> str:
    paragraphs=[p.strip() for p in text.splitlines() if p.strip()]
    words=set(re.findall(r'[^\W_]{3,}',query.casefold()))-set('yang dan dalam bagi untuk dengan apakah jelaskan terangkan sumber berdasarkan menurut berikan jangan ialah adalah boleh sahaja'.split())
    ranks=sorted(range(len(paragraphs)),key=lambda i:(-len(words & set(re.findall(r'[^\W_]{3,}',paragraphs[i].casefold()))),i))
    picked=set();size=0
    for i in ranks:
        for j in (i-1,i,i+1):
            if j<0 or j>=len(paragraphs) or j in picked:continue
            if size+len(paragraphs[j])+1>limit:continue
            picked.add(j);size+=len(paragraphs[j])+1
        if size>=limit-500:break
    return '\n'.join(paragraphs[i] for i in sorted(picked))


class SourceReader:
    def __init__(self,requester=request):
        self.requester=requester;self.robots={};self.cache={};self.limit=asyncio.Semaphore(2);self.workers=threading.BoundedSemaphore(2)
    def _allowed(self,url: str) -> bool:
        u=urlsplit(url);origin=f'https://{u.netloc}'
        item=self.robots.get(origin)
        if item is None or time.monotonic()-item[0]>3600:
            robots_url=origin+'/robots.txt'
            for _ in range(3):
                status,headers,data=self.requester(robots_url)
                if status not in (301,302,303,307,308):break
                robots_url=urljoin(robots_url,headers.get('location',''))
                if not allowed_url(robots_url):return False
            robot=urllib.robotparser.RobotFileParser()
            if status==404:robot.allow_all=True
            elif status==200:robot.parse(data.decode('utf-8',errors='replace').splitlines())
            else:robot.disallow_all=True
            self.robots[origin]=(time.monotonic(),robot)
            if len(self.robots)>128:self.robots.pop(next(iter(self.robots)))
            item=self.robots[origin]
        return item[1].can_fetch(UA,url)
    def _fetch(self,url: str):
        for _ in range(3):
            if not allowed_url(url) or not self._allowed(url):return None
            status,headers,data=self.requester(url)
            if status in (301,302,303,307,308):url=urljoin(url,headers.get('location',''));continue
            if status!=200:return None
            title,text=extract(data,headers.get('content-type',''),url)
            if len(text.strip())<40:return None
            metadata = {}
            if 'html' in headers.get('content-type',''):
                page = BeautifulSoup(data, 'html.parser')
                published = page.select_one('meta[property="article:published_time"], meta[name="datePublished"], meta[name="pubdate"], time[datetime]')
                if published:
                    value = published.get('content') or published.get('datetime')
                    if value:
                        from datetime import datetime
                        try:metadata['published_at'] = datetime.fromisoformat(value.replace('Z','+00:00')).isoformat()
                        except ValueError:pass
                author = page.select_one('meta[name="author"], meta[property="article:author"]')
                if author and author.get('content'):metadata['author'] = str(author['content'])[:200]
            return title,url,text,metadata
        return None
    def _fetch_guarded(self,url: str):
        # wait_for cancels its awaiter, not the native worker: keep the actual
        # fetch slot until the thread exits, even after an HTTP request times out.
        if not self.workers.acquire(blocking=False):return None
        try:return self._fetch(url)
        finally:self.workers.release()
    async def read(self,url: str,query: str):
        if not allowed_url(url):return None
        cached=self.cache.get(url)
        if cached and time.monotonic()-cached[0]<300:result=cached[1]
        else:
            async with self.limit:
                try:result=await asyncio.wait_for(asyncio.to_thread(self._fetch_guarded,url),timeout=8)
                except (OSError,ValueError,TimeoutError,http.client.HTTPException):return None
                except Exception:return None  # malformed public documents fail as unavailable
            if result:
                self.cache[url]=(time.monotonic(),result)
                if len(self.cache)>64:self.cache.pop(next(iter(self.cache)))
        if not result:return None
        title,final,text,metadata=result
        return {'title':title[:200],'url':final,'snippet':relevant_excerpt(text,query),'reference_type':'public_source_excerpt', **metadata}

    async def discover_bernama_title(self,title: str) -> list[dict[str,str]]:
        """Resolve a quoted title through the publisher's public search form."""
        from urllib.parse import urlencode
        url='https://www.bernama.com/bm/carian.php?'+urlencode({'terms':title,'submit':'cari'})
        def discover():
            if not self.workers.acquire(blocking=False):return []
            try:
                if not self._allowed(url):return []
                status,headers,data=self.requester(url)
                if status!=200 or 'html' not in headers.get('content-type',''):return []
                soup=BeautifulSoup(data,'html.parser');words=set(re.findall(r'[^\W_]+',title.casefold()))
                rows={}
                from api.source_policy import matches_publisher
                for link in soup.select('a[href]'):
                    target=urljoin(url,link['href']);label=link.get_text(' ',strip=True)
                    tokens=set(re.findall(r'[^\W_]+',label.casefold()))
                    if (allowed_url(target) and matches_publisher(target,['bernama.com'])
                            and urlsplit(target).path.startswith('/bm/') and 'news.php' in urlsplit(target).path
                            and words and len(words & tokens)/len(words)>=0.8):
                        rows[target]={'title':label[:200],'url':target,'snippet':label}
                return list(rows.values())[:2]
            finally:self.workers.release()
        async with self.limit:
            try:return await asyncio.wait_for(asyncio.to_thread(discover),timeout=8)
            except Exception:return []
