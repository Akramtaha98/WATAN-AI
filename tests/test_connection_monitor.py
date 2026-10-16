import base64
import importlib.util
import json
import os
from pathlib import Path
from unittest.mock import patch, Mock

import pytest

spec = importlib.util.spec_from_file_location('connection_monitor', Path(__file__).parents[1]/'deploy/connection_monitor.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

@pytest.fixture
def config(tmp_path):
    token = tmp_path/'token'; token.write_text(base64.b64encode(json.dumps({'t':'expected','s':'private'}).encode()).decode())
    binary=tmp_path/'cloudflared'; binary.write_text('binary'); binary.chmod(0o700)
    return dict(tunnel_id='expected',tunnel_name='named',tunnel_token_file=str(token),binary=str(binary),
                state_dir=str(tmp_path),connector_log=str(tmp_path/'connector.log'),model='warisan3',
                api_url='http://127.0.0.1:8501/api/health',model_url='http://127.0.0.1:8091/v1/models',
                public_health_url='https://example.test/api/health',telegram_token_file=str(token),chat_id=1)


def test_other_tunnel_cannot_supply_healthy_readiness(config):
    state=m.tunnel_health(config,processes={100:[]},ports={200:['127.0.0.1:20242']},getter=lambda *_:(200,{'readyConnections':4}))
    assert state['state']=='UNKNOWN'
    assert m.tunnel_health(config,processes={},ports={200:['127.0.0.1:20242']})['state']=='DOWN'


@pytest.mark.parametrize('code,data,state',[(200,{'readyConnections':4},'UP'),(200,{'readyConnections':0},'DOWN'),
    (503,{},'DOWN'),(200,{},'UNKNOWN'),(200,{'readyConnections':'4'},'UNKNOWN'),(0,{},'UNKNOWN')])
def test_connector_requires_measured_readiness(config,code,data,state):
    assert m.tunnel_health(config,processes={100:[]},ports={100:['127.0.0.1:20241']},getter=lambda *_:(code,data))['state']==state


def test_wrong_token_identity_fails_closed_even_if_an_endpoint_is_healthy(config):
    config['tunnel_id']='different'
    assert m.tunnel_health(config,processes={100:[]},ports={100:['127.0.0.1:20241']},getter=lambda *_:(200,{'readyConnections':4}))['state']=='UNKNOWN'


def test_api_does_not_infer_health_from_http_success_alone():
    assert m.api_health('url','warisan3',lambda *_:(200,{'status':'ready','model':'warisan3'}))['state']=='UP'
    assert m.api_health('url','warisan3',lambda *_:(200,{'status':'ready','model':'other'}))['state']=='UNKNOWN'
    assert m.api_health('url','warisan3',lambda *_:(503,{}))['state']=='DOWN'


def test_missing_model_key_is_unknown_and_remote_access_is_not_claimed(config):
    with patch.dict(os.environ,{},clear=True),patch.object(m,'tunnel_health',return_value=m.result('UP','4 connections')):
        checks=m.collect(config,getter=lambda *_:(200,{'status':'ready','model':'warisan3'}))
    assert checks['model']['state']=='UNKNOWN'
    text=m.message(config,checks)
    assert 'H200 is online' not in text
    assert 'not tested' in text and 'UNKNOWN' in text


def test_telegram_delivery_failure_does_not_block_recovery(config):
    with patch.object(m,'report',side_effect=RuntimeError('failed')):
        m.notify(config)  # Must return normally; recovery cannot depend on Telegram.


def test_rolling_replacement_retires_only_the_matching_named_connector(config):
    process=Mock(pid=101);process.poll.return_value=None
    with patch.object(m,'named_processes',return_value={100:['old-without-auto-update-flag']}), \
         patch.object(m,'tunnel_health',return_value=m.result('UP','4 connections')), \
         patch.object(m,'notify'),patch.object(m.time,'sleep'), \
         patch.object(m.subprocess,'Popen',return_value=process) as spawn,patch.object(m.os,'kill') as kill,patch.object(m.socket,'socket') as sock:
        sock.return_value.__enter__.return_value.getsockname.return_value=('127.0.0.1',20251)
        m.ensure(config,roll=True)
    kill.assert_called_once_with(100,m.signal.SIGTERM)
    args=spawn.call_args.args[0]
    assert '--no-autoupdate' in args and 'http2' in args and config['tunnel_token_file'] in args
    assert spawn.call_args.kwargs['close_fds'] is True


def test_failed_replacement_preserves_the_old_connector(config):
    process=Mock(pid=101);process.poll.return_value=1
    with patch.object(m,'named_processes',return_value={100:[]}),patch.object(m,'tunnel_health',return_value=m.result('DOWN','no connections')), \
         patch.object(m,'notify'),patch.object(m.time,'sleep'),patch.object(m.subprocess,'Popen',return_value=process),patch.object(m.os,'kill') as kill,patch.object(m.socket,'socket') as sock:
        sock.return_value.__enter__.return_value.getsockname.return_value=('127.0.0.1',20251)
        with pytest.raises(RuntimeError,match='existing connectors retained'):
            m.ensure(config,roll=True)
    kill.assert_not_called()
