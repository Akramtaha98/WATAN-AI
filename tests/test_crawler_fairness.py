import asyncio
import sys
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'warisan_pipeline'))
from continuous_malay_crawler import CrawlerDaemon


def test_busy_news_feed_cannot_starve_wikipedia():
    async def run():
        daemon=CrawlerDaemon.__new__(CrawlerDaemon)
        daemon.cycle_no=0
        daemon.stop_evt=asyncio.Event()
        daemon.cfg=SimpleNamespace(max_articles_per_cycle=2)
        daemon.totals=Counter()
        daemon._write_metrics=lambda *args:None
        seen=[]
        closed=[]
        async def items(name):
            try:
                for n in range(50):
                    yield SimpleNamespace(doc=SimpleNamespace(source_name=name,text='text',title='title',url='https://example.test'))
            finally:closed.append(name)
        daemon._rss_items=lambda st:items('news')
        daemon._wiki_items=lambda st:items('wiki')
        async def handle(item,*args):seen.append(item.doc.source_name)
        daemon._handle=handle
        await daemon.cycle()
        assert seen==['news','wiki']
        assert set(closed)=={'news','wiki'}
    asyncio.run(run())
