#!/usr/bin/env python3
"""Independent, user-owned vision supervisor; never adopts or stops text services.

Linux/H200 only at runtime. Uses the vLLM 0.30 launcher module so the existing
text watchdog's broad `vllm serve` pattern cannot accidentally adopt this service.
"""
from __future__ import annotations
import argparse
import base64
import csv
import fcntl
import io
import json
import math
import os
import re
from pathlib import Path
import secrets
import signal
import shutil
import socket
import stat
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib

MODEL='Qwen/Qwen2.5-VL-3B-Instruct'
ENTRY='vllm.entrypoints.launchers.api_server.entry'
STATE=Path.home()/'.warisan/vision'
PYTHON=Path.home()/'vllm_env/bin/python'


def capacity(total: int, free: int, fraction: float) -> dict:
    if not math.isfinite(fraction) or not 0 < fraction <= .5 or not 0 < free <= total:
        raise ValueError('Invalid GPU budget or memory measurement')
    budget=math.ceil(total*fraction)
    headroom=max(8192, math.ceil(total*.05))
    if budget < 16384 or budget+headroom > free:
        raise ValueError(f'Insufficient capacity: budget={budget} MiB, headroom={headroom} MiB, free={free} MiB')
    return {'budget_mib':budget,'headroom_mib':headroom,'free_mib':free,'total_mib':total}


def gpu_rows() -> list[dict]:
    r=subprocess.run(['nvidia-smi','--query-gpu=index,uuid,memory.total,memory.free','--format=csv,noheader,nounits'],
                     check=True,capture_output=True,text=True,timeout=15)
    return [{'index':int(i),'uuid':u.strip(),'total':int(t),'free':int(f)} for i,u,t,f in csv.reader(r.stdout.splitlines())]


def allowed_gpu(row: dict) -> None:
    # Respect explicit scheduler/CUDA assignments rather than treating idle as allocated.
    for name in ('CUDA_VISIBLE_DEVICES','SLURM_JOB_GPUS'):
        value=os.environ.get(name)
        if value is not None:
            tokens={v.strip() for v in value.split(',')}
            if str(row['index']) not in tokens and row['uuid'] not in tokens:
                raise ValueError(f'GPU {row["index"]} is outside {name}; no service started')


def private_write(path: Path, data: dict) -> None:
    tmp=path.with_name(path.name+'.'+secrets.token_hex(8)+'.tmp')
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f);f.write('\n')
    os.replace(tmp,path)


def key_file(state: Path=STATE) -> str:
    path=state/'api-key'
    try:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as f:f.write(secrets.token_urlsafe(32)+'\n')
    except FileExistsError:pass
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600:
        raise ValueError('Vision key must be a regular, user-owned mode-600 file')
    key=path.read_text().strip()
    if len(key)<32:raise ValueError('Vision key is missing/invalid')
    return key


def identity(pid: int) -> dict:
    path=Path(f'/proc/{pid}')
    if path.stat().st_uid!=os.getuid():raise ValueError('Process is not owned by this user')
    # comm may contain spaces/parentheses; fields after its final ')' start at state.
    tail=(path/'stat').read_text().rsplit(')',1)[1].split()
    return {'pid':pid,'start_ticks':tail[19]}


def matches(record: dict, kind: str) -> bool:
    try:
        expected={k:record[k] for k in ('pid','start_ticks')}
        if identity(record['pid'])!=expected:return False
        cmd=Path(f'/proc/{record["pid"]}/cmdline').read_bytes().split(b'\0')
        if kind=='supervisor':return b'supervise' in cmd and any(c.endswith(b'/vision_service.py') for c in cmd)
        environ=Path(f'/proc/{record["pid"]}/environ').read_bytes().split(b'\0')
        return ('WATAN_VISION_INSTANCE='+record['instance']).encode() in environ
    except (OSError,ValueError,KeyError,TypeError):return False


def read_record(name: str) -> dict:
    try:return json.loads((STATE/(name+'.json')).read_text())
    except (OSError,ValueError):return {}


def probe(path: str, key: str='', body: dict | None=None, port: int=8092, timeout: int=5) -> dict:
    headers={'Content-Type':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    req=urllib.request.Request(f'http://127.0.0.1:{port}{path}',headers=headers,
        data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req,timeout=timeout) as r:
        data=r.read(100_000)
        return json.loads(data) if data else {}


def vision_ready(key: str) -> bool:
    try:return any(m.get('id')=='watan-vision' for m in probe('/v1/models',key).get('data',[]))
    except (OSError,ValueError,TypeError):return False


def text_ready() -> bool:
    try:probe('/health',port=8091);return True
    except (OSError,ValueError):return False


def command(gpu_fraction: float) -> list[str]:
    return [str(PYTHON),'-m',ENTRY,'--model',MODEL,'--host','127.0.0.1','--port','8092',
        '--served-model-name','watan-vision','--max-model-len','8192','--tensor-parallel-size','1',
        '--limit-mm-per-prompt','{"image":1,"video":0}', '--mm-processor-kwargs','{"max_pixels":1003520}',
        '--max-num-seqs','1','--gpu-memory-utilization',str(gpu_fraction),'--no-enable-log-requests',
        '--no-enable-log-outputs']


def child_environment(row: dict, key: str, instance: str) -> dict:
    # Do not leak the text/gateway/search credentials into an unrelated service.
    allowed=('HOME','PATH','LANG','LC_ALL','LD_LIBRARY_PATH','HF_HOME','HF_HUB_CACHE','TRANSFORMERS_CACHE','TMPDIR')
    env={k:v for k,v in os.environ.items() if k in allowed}
    env['PATH']=str(PYTHON.parent)+os.pathsep+env.get('PATH',os.defpath)
    env.update(CUDA_VISIBLE_DEVICES=row['uuid'],VLLM_API_KEY=key,VLLM_NO_USAGE_STATS='1',VLLM_LOGGING_LEVEL='INFO',WATAN_VISION_INSTANCE=instance)
    cuda_link=Path.home()/'libcuda_link'
    if cuda_link.is_dir():env['LD_LIBRARY_PATH']=str(cuda_link)+':'+env.get('LD_LIBRARY_PATH','')
    return env


def stop_child(record: dict) -> None:
    if not matches(record,'child'):return
    pid=record['pid']
    if os.getpgid(pid)!=pid:raise ValueError('Refusing to stop an unowned process group')
    os.killpg(pid,signal.SIGTERM)
    for _ in range(30):
        if not matches(record,'child'):return
        time.sleep(1)
    if matches(record,'child'):os.killpg(pid,signal.SIGKILL)


def supervise(gpu: int, fraction: float) -> None:
    with (STATE/'supervisor.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        private_write(STATE/'supervisor.json',identity(os.getpid()))
        key=key_file();stopping=False;child=None
        def halt(*_):
            nonlocal stopping
            stopping=True
        signal.signal(signal.SIGTERM,halt);signal.signal(signal.SIGINT,halt)
        try:
            # Bound automatic recovery: no endless download/OOM crash loop.
            for attempt in range(3):
                if stopping:return
                row=next(r for r in gpu_rows() if r['index']==gpu);allowed_gpu(row)
                budget=capacity(row['total'],row['free'],fraction)
                print(json.dumps({'event':'capacity_checked','gpu':gpu,**budget}),flush=True)
                with socket.socket() as sock:
                    if sock.connect_ex(('127.0.0.1',8092))==0:raise ValueError('Port 8092 is already occupied; no adoption')
                instance=secrets.token_hex(16)
                with (STATE/'model.log').open('ab') as log:
                    os.chmod(STATE/'model.log',0o600)
                    child=subprocess.Popen(command(fraction),env=child_environment(row,key,instance),stdout=log,stderr=log,start_new_session=True)
                record={**identity(child.pid),'instance':instance};private_write(STATE/'child.json',record)
                deadline=time.monotonic()+1800;ever_ready=False;failures=0
                while child.poll() is None and not stopping:
                    ok=vision_ready(key)
                    if ok and not ever_ready:
                        print(json.dumps({'event':'VISION_READY','pid':child.pid,'gpu':gpu,'model':'watan-vision'}),flush=True)
                    ever_ready |= ok
                    if ever_ready:
                        failures=0 if ok else failures+1
                        if failures>=3:break
                    elif time.monotonic()>deadline:break
                    time.sleep(5)
                stop_child(record);child.wait(timeout=40);child=None
                if stopping:return
                print(json.dumps({'event':'vision_restart','attempt':attempt+1}),flush=True)
                time.sleep(15*(attempt+1))
            raise ValueError('Vision failed three starts; inspect model.log before another start')
        finally:
            if child is not None:stop_child(read_record('child'))


def start(gpu: int,fraction: float) -> dict:
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True);os.chmod(STATE,0o700)
    with (STATE/'start.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if matches(read_record('supervisor'),'supervisor'):raise ValueError('Vision supervisor already running; use status')
        row=next(r for r in gpu_rows() if r['index']==gpu);allowed_gpu(row)
        budget=capacity(row['total'],row['free'],fraction)
        if not text_ready():raise ValueError('Text service on 8091 is not healthy; no vision start')
        text_pid=int((Path.home()/'.warisan/run/vllm.pid').read_text().strip())
        baseline=identity(text_pid);private_write(STATE/'text-baseline.json',baseline)
        launch_env=child_environment(row,'help-probe-unused','help-probe')
        ninja=shutil.which('ninja',path=launch_env['PATH'])
        if ninja is None:
            raise ValueError('ninja is unavailable; install ninja with ~/vllm_env/bin/python -m pip install ninja')
        subprocess.run([ninja,'--version'],check=True,capture_output=True,text=True,timeout=15,env=launch_env)
        # Fail before a model download if this installed vLLM has incompatible flags.
        help_result=subprocess.run([str(PYTHON),'-m',ENTRY,'--help=all'],capture_output=True,text=True,timeout=90,env=child_environment(row,'help-probe-unused','help-probe'))
        help_text=help_result.stdout+help_result.stderr
        if help_result.returncode or any(flag not in help_text for flag in ('--no-enable-log-requests','--no-enable-log-outputs','--mm-processor-kwargs')):
            raise ValueError('Installed vLLM launcher/options differ; inspect help before launching')
        key_file()
        private_write(STATE/'config.json',{'gpu':gpu,'gpu_fraction':fraction,'model':MODEL,**budget})
        with (STATE/'supervisor.log').open('ab') as log:
            os.chmod(STATE/'supervisor.log',0o600)
            process=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'supervise','--gpu',str(gpu),
                '--gpu-fraction',str(fraction)],stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
            # Publish identity before returning so an immediate wait sees STARTING.
            private_write(STATE/'supervisor.json',identity(process.pid))
        return {'supervisor_pid':process.pid,'gpu':gpu,**budget,'state':'STARTING','log':str(STATE/'model.log')}


def status() -> dict:
    supervisor=read_record('supervisor');child=read_record('child');ready=False
    if matches(child,'child'):ready=vision_ready(key_file())
    text_same=False
    try:text_same=identity(read_record('text-baseline')['pid'])==read_record('text-baseline')
    except (OSError,ValueError,KeyError):pass
    return {'state':'UP' if ready else 'STARTING' if matches(supervisor,'supervisor') else 'DOWN',
        'vision_pid':child.get('pid'),'supervisor_pid':supervisor.get('pid'),'text_healthy':text_ready(),
        'text_pid_unchanged':text_same,'vision_model':'watan-vision','port':8092,'bind':'127.0.0.1',
        'allocation':read_record('config')}


def color_image(red: bool, size: int=64) -> str:
    if size not in (64,224,448):raise ValueError('Unsupported diagnostic image size')
    def chunk(tag,data):return struct.pack('!I',len(data))+tag+data+struct.pack('!I',zlib.crc32(tag+data)&0xffffffff)
    pixel=b'\xff\x00\x00' if red else b'\x00\x00\xff'
    raw=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress((b'\0'+pixel*size)*size))+chunk(b'IEND',b'')
    return 'data:image/png;base64,'+base64.b64encode(raw).decode()


def smoke() -> dict:
    key=key_file();results=[]
    try:probe('/v1/models');raise ValueError('Vision endpoint accepted an unauthenticated request')
    except urllib.error.HTTPError as e:
        if e.code!=401:raise
    for size in (224,448):
        for red in (True,False):
            data=probe('/v1/chat/completions',key,{'model':'watan-vision','max_tokens':32,'temperature':0,
                'messages':[{'role':'user','content':[{'type':'text','text':'Apakah warna utama imej ini? Jawab satu perkataan sahaja.'},
                    {'type':'image_url','image_url':{'url':color_image(red,size)}}]}]},timeout=90)
            c=data['choices'][0];answer=c['message']['content'].strip()
            expected=('merah','red') if red else ('biru','blue')
            ok=c.get('finish_reason')=='stop' and any(word in re.findall(r'\w+',answer.lower()) for word in expected)
            results.append({'size':size,'color':'red' if red else 'blue','answer':answer[:100],'pass':ok})
    state=status()
    if not (state['state']=='UP' and state['text_healthy'] and state['text_pid_unchanged']):raise ValueError('Coexistence check failed: '+json.dumps(state))
    if not all(r['pass'] for r in results):raise ValueError('Image smoke failed: '+json.dumps(results))
    return {'status':'VISION_SMOKE_PASS','scope':'service and 224/448 pixel color controls only',
            'known_limitations':['64x64 blue control misidentified as black; small images require separate handling',
                                 'Document understanding and website integration not certified by this check'],
            'cases':results,**state}


def diagnose() -> dict:
    """Read-only inference probes; diagnostic results never override the smoke gate."""
    key=key_file();results=[]
    for size in (64,224,448):
        for red in (True,False):
            data=probe('/v1/chat/completions',key,{'model':'watan-vision','max_tokens':32,'temperature':0,
                'messages':[{'role':'user','content':[{'type':'text','text':'Apakah warna utama imej ini? Jawab satu perkataan sahaja.'},
                    {'type':'image_url','image_url':{'url':color_image(red,size)}}]}]},timeout=90)
            choice=data['choices'][0]
            row={'size':size,'expected':'merah' if red else 'biru',
                 'answer':choice['message']['content'][:200],'finish_reason':choice.get('finish_reason')}
            results.append(row);print(json.dumps({'diagnostic':row},ensure_ascii=False),flush=True)
    return {'event':'VISION_DIAGNOSTIC_ONLY','cases':results,**status()}


def wait_ready() -> dict:
    deadline=time.monotonic()+1800
    last_report=0.0
    while time.monotonic()<deadline:
        state=status()
        if state['state']=='UP':return smoke()
        if state['state']=='DOWN':raise ValueError('Vision supervisor stopped; inspect ~/.warisan/vision/supervisor.log and model.log')
        if time.monotonic()-last_report>=30:
            print(json.dumps({'event':'VISION_STARTING','supervisor_pid':state['supervisor_pid'],
                              'text_healthy':state['text_healthy']}),flush=True)
            last_report=time.monotonic()
        time.sleep(5)
    raise ValueError('Vision startup wait timed out; inspect status/logs. No text process was stopped.')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['start','supervise','status','stop','smoke','wait','diagnose']);parser.add_argument('--gpu',type=int,default=1);parser.add_argument('--gpu-fraction',type=float,default=.25);args=parser.parse_args()
    try:
        if args.action=='start':print(json.dumps(start(args.gpu,args.gpu_fraction)))
        elif args.action=='supervise':supervise(args.gpu,args.gpu_fraction)
        elif args.action=='status':print(json.dumps(status()))
        elif args.action=='smoke':print(json.dumps(smoke(),ensure_ascii=False))
        elif args.action=='diagnose':print(json.dumps(diagnose(),ensure_ascii=False))
        elif args.action=='wait':print(json.dumps(wait_ready(),ensure_ascii=False))
        else:
            record=read_record('supervisor')
            if not matches(record,'supervisor'):raise ValueError('No verified vision supervisor to stop')
            os.kill(record['pid'],signal.SIGTERM);print('Vision supervisor stopping; text untouched')
    except (OSError,ValueError,StopIteration,subprocess.SubprocessError) as exc:
        print('VISION_SERVICE_ERROR:',str(exc),file=sys.stderr);sys.exit(1)
