"""Configure expiry, standalone knowledge service and migrate old automatic pins.
Run while API is stopped, before starting the offline knowledge service.
"""
from __future__ import annotations
import os
from pathlib import Path
from api.knowledge_ownership import knowledge_lease

def configure() -> None:
    env = Path(os.environ.get('WARISAN_ENV', str(Path.home()/'.warisan/candidate.env')))
    with env.open('a') as f:
        f.write("\n# Independent collection and 90-day active-knowledge retention\n"
                "export CRAWLER_ENABLED=1\n"
                "export WARISAN_SERVICES='vllm api crawler knowledge'\n"
                "export RETENTION_DAYS=90\n"
                "export RETENTION_PERMANENT_TYPES='dbp_rules'\n"
                "export RETENTION_ARCHIVE=true\n"
                "export RETENTION_INTERVAL_S=21600\n")
    env.chmod(0o600)
    from api.main import Settings, ChromaRetriever
    s = Settings.from_env()
    with knowledge_lease(s.chroma_persist_dir):
        col = ChromaRetriever(s.chroma_persist_dir,s.general_collection,False,True)
        page = col.get(where={'source_type':{'$in':['wikipedia','rss_news','news','web','dbp_document','dbp_provided']}}, include=['metadatas'])
        ids=[]; metas=[]
        for id_, meta in zip(page['ids'],page['metadatas']):
            if meta.get('permanent') and not meta.get('retention_pinned'):
                ids.append(id_); metas.append({**meta,'permanent':False})
        if ids:
            col.update_metadata(ids,metas)
        print('KNOWLEDGE_POLICY_CONFIGURED automatic_pins_removed='+str(len(ids)))

if __name__ == '__main__': configure()
