"""API/CPU-worker-only activation from an already tested staging directory.

Keeps the live checkout's unrelated modifications and private configuration.
Rolls back changed files/configuration if local health or preserved PIDs fail.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import time
from urllib.request import urlopen

FILES = ['api/main.py','api/request_usage.py','api/query_contextualizer.py','api/provided_context.py',
    'api/verified_feedback.py','api/general_assistance.py','api/grounding.py',
    'api/language_assistance.py','api/output_policy.py','api/post_processor.py','api/correction.py','api/text_processing.py',
    'api/semantic_evidence.py','api/source_policy.py','api/source_reader.py','api/system_prompts.py',
    'deploy/feedback_worker.py','deploy/feedback_worker.sh','deploy/import_feedback.py',
    'scripts/continuous_exam.py']
BUILD = '2026-10-23.h200-platform-1'


def atomic_copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix='.repair-')
    os.close(fd)
    try:
        shutil.copy2(source, tmp)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def activate(stage: Path):
    root = Path('/home/akramtaha/wantan-production-candidate')
    private = Path.home()/'.warisan'
    envfile = private/'candidate.env'
    credentials = private/'feedback-worker.env'
    for file in (envfile, credentials):
        assert file.is_file() and not file.is_symlink() and not file.stat().st_mode & 0o077, 'Private configuration required'
    for rel in FILES:
        assert (stage/rel).is_file(), 'Incomplete tested staging directory'
    runenv={**os.environ, 'WARISAN_ROOT':str(root), 'WARISAN_ENV':str(envfile)}
    def ctl(action, service):
        subprocess.run(['bash',str(root/'deploy/warisan_ctl.sh'),action,service],env=runenv,cwd=root,check=True)
    preserved={name:int((private/'run'/f'{name}.pid').read_text()) for name in ('vllm','tunnel')}
    for pid in preserved.values():os.kill(pid,0)
    backup=private/'releases'/('evidence-repair-'+time.strftime('%Y%m%d-%H%M%S'))
    backup.mkdir(parents=True,mode=0o700)
    existed=[]
    for rel in [*FILES,'deploy/warisan_ctl.sh']:
        if (root/rel).exists():
            (backup/rel).parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(root/rel,backup/rel);existed.append(rel)
    shutil.copy2(envfile,backup/'candidate.env')
    (backup/'manifest.json').write_text(json.dumps({'existing_files':existed,'files':FILES,'preserved':preserved}))
    try:
        for rel in FILES:atomic_copy(stage/rel,root/rel)
        manager=root/'deploy/warisan_ctl.sh'
        text=manager.read_text()
        assert 'export REQUEST_TIMEOUT_S=48' in text or 'export REQUEST_TIMEOUT_S=15' in text
        manager.write_text(text.replace('export REQUEST_TIMEOUT_S=48','export REQUEST_TIMEOUT_S=15'))
        services=subprocess.check_output(['bash','-c','source "$1"; printf "%s" "${WARISAN_SERVICES:-vllm api}"','repair',str(envfile)],text=True)
        if 'reviewworker' not in services.split():services+=' reviewworker'
        settings={'WARISAN_SERVICES':services,'PAT_REVIEWWORKER':'deploy.feedback_worker',
            'REVIEWWORKER_CMD':'exec bash /home/akramtaha/wantan-production-candidate/deploy/feedback_worker.sh',
            'WATAN_VERIFIED_FEEDBACK_DIR':str(private/'verified-feedback'),
            'REQUEST_TIMEOUT_S':'15','LLM_TIMEOUT_S':'10'}
        envfile.write_text(envfile.read_text()+'\n# Verified feedback and bounded response repair\n'+''.join('export '+k+'='+shlex.quote(v)+'\n' for k,v in settings.items()))
        envfile.chmod(0o600)
        (private/'verified-feedback').mkdir(mode=0o700,exist_ok=True)
        (private/'feedback-artifacts').mkdir(mode=0o700,exist_ok=True)
        subprocess.run(['/home/akramtaha/rag_env/bin/python','-c','import py_compile; [py_compile.compile(p,doraise=True) for p in '+repr([f for f in FILES if f.endswith('.py')])+']'],cwd=root,check=True)
        ctl('start','reviewworker')
        ctl('restart','api')
        # Refresh operational-outcome scoring without touching model/tunnel.
        ctl('restart','exam')
        with urlopen('http://127.0.0.1:8501/api/health',timeout=12) as response:health=json.load(response)
        assert health['release_build']==BUILD and health['status']=='ready'
        assert health['budgets']['request_seconds']<=15 and health['capabilities']['verified_feedback']
        for name,pid in preserved.items():
            assert int((private/'run'/f'{name}.pid').read_text())==pid
            os.kill(pid,0)
        worker=int((private/'run/reviewworker.pid').read_text());os.kill(worker,0)
        print(json.dumps({'event':'EVIDENCE_REPAIR_ACTIVE','build':BUILD,'budgets':health['budgets'],
            'preserved_pids':preserved,'worker_pid':worker,'rollback':str(backup)}))
    except BaseException:
        try:ctl('stop','reviewworker')
        except Exception:pass
        for rel in [*FILES,'deploy/warisan_ctl.sh']:
            if rel in existed:atomic_copy(backup/rel,root/rel)
            elif (root/rel).exists():(root/rel).unlink()
        atomic_copy(backup/'candidate.env',envfile)
        ctl('restart','api')
        ctl('restart','exam')
        print('EVIDENCE_REPAIR_ROLLED_BACK')
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',type=Path)
    activate(parser.parse_args().stage)
