"""Enable bounded DBP discovery in the existing crawler, not another DB writer."""
import json
from pathlib import Path
from urllib.parse import urlencode
state=Path('/home/akramtaha/.warisan/crawler')
Path('/home/akramtaha/DBP-Inbox').mkdir(mode=0o700,exist_ok=True)
p=state/'config.json';cfg=json.loads(p.read_text())
topics=['kata sendi','ayat perintah','ayat penyata','imbuhan','ejaan','kata majmuk','kata pemeri','papan putih','takaful','tercacak','peribahasa','sintaksis','morfologi']
cfg['dbp_documents']={'enabled':True,'inventory_path':str(state/'dbp_inventory.sqlite3'),
 'provided_directory':'/home/akramtaha/DBP-Inbox','max_documents_per_cycle':8,'max_inventory':10000,'max_bytes':20000000,'refresh_days':7,
 'seeds':['https://dbp.gov.my/wp-sitemap.xml','https://dbp.gov.my/']+
 ['https://prpm.dbp.gov.my/Cari1?'+urlencode({'d':'175768','keyword':t}) for t in topics]}
p.write_text(json.dumps(cfg,ensure_ascii=False,indent=2))
env=Path('/home/akramtaha/.warisan/candidate.env')
with env.open('a') as f:f.write("\nexport RETENTION_PERMANENT_TYPES='wikipedia,dbp_rules,dbp_document,dbp_provided'\n")
print('PUBLIC_DBP_DISCOVERY_ENABLED; inventory tracks pending, retry, exported and needs_review; coverage is incomplete')
