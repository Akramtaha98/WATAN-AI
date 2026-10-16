import importlib.util
import os
import stat
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('vision_service',Path(__file__).parents[1]/'deploy/vision_service.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)


def test_measured_h200_allocation_has_large_margin():
    result=v.capacity(143771,143154,.25)
    assert result['budget_mib']==35943
    assert result['budget_mib']+result['headroom_mib']<143154


@pytest.mark.parametrize('free,fraction',[(40000,.25),(143154,float('nan')),(143154,0),(143154,.9),(143154,.05),(-1,.25)])
def test_unsafe_or_invalid_memory_allocations_fail(free,fraction):
    with pytest.raises(ValueError):v.capacity(143771,free,fraction)


def test_gpu_visibility_is_respected(monkeypatch):
    row={'index':1,'uuid':'GPU-example'}
    monkeypatch.setenv('CUDA_VISIBLE_DEVICES','0')
    with pytest.raises(ValueError):v.allowed_gpu(row)
    monkeypatch.setenv('CUDA_VISIBLE_DEVICES','GPU-example')
    monkeypatch.delenv('SLURM_JOB_GPUS',raising=False)
    v.allowed_gpu(row)
    monkeypatch.setenv('SLURM_JOB_GPUS','0')
    with pytest.raises(ValueError):v.allowed_gpu(row)


def test_key_created_once_private_and_not_in_command(tmp_path):
    key=v.key_file(tmp_path)
    assert len(key)>=32 and v.key_file(tmp_path)==key
    assert stat.S_IMODE((tmp_path/'api-key').stat().st_mode)==0o600
    assert key not in ' '.join(v.command(.25)) and '--api-key' not in v.command(.25)
    (tmp_path/'api-key').chmod(0o644)
    with pytest.raises(ValueError):v.key_file(tmp_path)


def test_symlink_key_rejected(tmp_path):
    target=tmp_path/'other';target.write_text('a'*40);target.chmod(0o600)
    (tmp_path/'api-key').symlink_to(target)
    with pytest.raises(ValueError):v.key_file(tmp_path)


def test_child_environment_isolates_gpu_and_secrets(monkeypatch):
    monkeypatch.setenv('GATEWAY_TOKEN','must-not-leak')
    monkeypatch.setenv('TAVILY_API_KEY','must-not-leak')
    monkeypatch.setenv('VLLM_API_KEY','text-secret')
    env=v.child_environment({'uuid':'GPU-one'},'vision-secret','instance')
    assert env['PATH'].split(os.pathsep)[0]==str(v.PYTHON.parent)
    assert env['CUDA_VISIBLE_DEVICES']=='GPU-one' and env['VLLM_API_KEY']=='vision-secret'
    assert 'GATEWAY_TOKEN' not in env and 'TAVILY_API_KEY' not in env
    cmd=v.command(.25)
    assert cmd[2]==v.ENTRY and 'serve' not in cmd
    assert cmd[cmd.index('--port')+1]=='8092'
    assert cmd[cmd.index('--host')+1]=='127.0.0.1'
    assert '--no-enable-log-requests' in cmd


def test_stop_never_signals_unknown_process(monkeypatch):
    monkeypatch.setattr(v,'matches',lambda *_:False)
    monkeypatch.setattr(v.os,'killpg',lambda *_:pytest.fail('must not signal unknown process'))
    v.stop_child({'pid':1234})


def test_owned_pid_without_matching_process_group_is_not_stopped(monkeypatch):
    monkeypatch.setattr(v,'matches',lambda *_:True)
    monkeypatch.setattr(v.os,'getpgid',lambda _:999)
    monkeypatch.setattr(v.os,'killpg',lambda *_:pytest.fail('must not signal unrelated group'))
    with pytest.raises(ValueError):v.stop_child({'pid':1234})


def test_generated_red_blue_smoke_controls_are_real_distinct_pngs():
    import base64,io
    from PIL import Image
    for red in [True,False]:
        with Image.open(io.BytesIO(base64.b64decode(v.color_image(red).split(',')[1]))) as im:
            assert im.getpixel((5,5))==((255,0,0) if red else (0,0,255))


def test_insufficient_capacity_never_launches_a_model(monkeypatch,tmp_path):
    monkeypatch.setattr(v,'STATE',tmp_path)
    monkeypatch.setattr(v,'gpu_rows',lambda:[{'index':1,'uuid':'GPU-1','total':143771,'free':20000}])
    monkeypatch.setattr(v,'allowed_gpu',lambda _:None)
    monkeypatch.setattr(v.subprocess,'Popen',lambda *_a,**_k:pytest.fail('No model should launch'))
    with pytest.raises(ValueError,match='Insufficient capacity'):v.start(1,.25)
