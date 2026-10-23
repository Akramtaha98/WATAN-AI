"""Configure JSONL handoff; the API alone writes its Chroma database."""
from pathlib import Path
import datetime,json,shlex,shutil
root=Path('/home/akramtaha/wantan-production-candidate')
state=Path('/home/akramtaha/.warisan/crawler')
state.mkdir(parents=True,exist_ok=True)
config=json.loads((root/'warisan_pipeline/crawler_config.json').read_text())
config.update(db_path=str(state/'history.sqlite3'),out_path=str(state/'live_knowledge_chunks.jsonl'),
 log_path=str(state/'crawler.log'),metrics_path=str(state/'metrics.json'),lock_path=str(state/'crawler.lock'),
 chroma_enable=False,max_articles_per_cycle=48,interval_min=20,cycle_timeout_min=15)
config['wikipedia']['max_per_cycle']=24
config['wikipedia']['min_bytes']=3000
# Leave robots and publisher opt-out enforcement enabled.
config['ignore_ai_optout']=False
(state/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2))
env=Path('/home/akramtaha/.warisan/candidate.env')
backup=env.with_name('candidate.env.backup-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
shutil.copy2(env,backup)
updates={'LANGUAGE_ASSISTANCE_ENABLED':'true','CRAWLER_ENABLED':'1',
 'WARISAN_SERVICES':'vllm api crawler','LIVE_JSONL_PATH':str(state/'live_knowledge_chunks.jsonl'),
 'LIVE_OFFSET_PATH':str(state/'ingest.offset'),'LIVE_INGEST_INTERVAL_S':'15',
 'CRAWLER_CMD':f'exec /home/akramtaha/rag_env/bin/python {root}/warisan_pipeline/continuous_malay_crawler.py --config {state}/config.json'}
with env.open('a') as f:
 f.write('\n# Live knowledge handoff and bounded language assistance, 2026-10-20\n')
 for k,v in updates.items(): f.write(f'export {k}={shlex.quote(v)}\n')
env.chmod(0o600)
print('LIVE_CRAWLER_CONFIGURED; secrets preserved; API is sole Chroma writer')
