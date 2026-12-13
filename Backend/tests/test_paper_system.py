from pathlib import Path
import json
import sqlite3
import sys

from fastapi.testclient import TestClient
import pytest

from app.paper_system import Experiment, create_paper_app

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'EA/Tests/IntegratedPaper'))
import build_kernel

@pytest.fixture(scope='module')
def kernel(tmp_path_factory):
    return build_kernel.compile_kernel(tmp_path_factory.mktemp('native-paper')/'kernel')

@pytest.fixture
def client(kernel,tmp_path):
    with TestClient(create_paper_app(kernel,archive_path=tmp_path/'runs.sqlite3')) as c:
        c.db_path=tmp_path/'runs.sqlite3'
        yield c

ORIGIN={'Origin':'http://testserver'}
def command(kind,value=0):return {'kind':kind,'value':value}
def inputs(*actions,**kwargs):return {'actions':list(actions),**kwargs}
def post(client,value):return client.post('/api/paper/evaluate',json=value,headers=ORIGIN)
def run():return inputs(command('select',0),command('mode',1),command('advance',20))

def test_native_flow_not_python_mirror(client):
    r=post(client,run());assert r.status_code==200
    data=r.json();s=data['state']
    assert len(data['kernel_sha256'])==64 and data['command_sequence']==3
    assert s['accepted']>0 and len(s['positions'])<=5 and len(s['instruments'])==10
    assert s['order_capability'] is False and s['broker_connected'] is False
    assert s['evaluated']==s['accepted']+s['refused']
    assert all(i['last_quote_msc']==s['now_msc'] for i in s['instruments'])
    assert post(client,run()).json()==data

def test_restart_keeps_exposure_no_entry_authority(client):
    first=post(client,run()).json()['state']
    updated=run();updated['actions'].append(command('restart'))
    s=post(client,updated).json()['state']
    assert s['requested_mode']=='Off' and s['selected']==-1 and s['context']==2
    assert s['positions']==first['positions'] and s['peak_cents']==first['peak_cents']
    assert s['intent_count']==first['intent_count']

def test_unresolved_after_restart_no_resend(client):
    actions=[command('select',0),command('mode',1),command('unknown_next'),command('advance',10),command('restart'),command('select',0),command('mode',1),command('advance',10)]
    s=post(client,inputs(*actions)).json()['state']
    assert s['pending_id']==1 and s['reserved_risk_cents']>0 and s['intent_count']==1 and not s['positions']
    assert s['intents'][0]['state']==2
    s=post(client,inputs(*actions,command('discard_unknown'))).json()['state']
    assert s['pending_id']==0 and s['intents'][0]['simulated_outcome']==2

def test_off_management_and_latched_faults(client):
    actions=run()['actions']+[command('mode',0),command('audit_fault'),command('storage_fault'),command('select',1),command('advance',10)]
    s=post(client,inputs(*actions)).json()['state']
    assert s['accepted']==7 and s['trades'] and s['audit_fault'] and s['storage_fault']
    assert s['selected']==1 and s['requested_mode']=='Off'

def test_feed_missing_not_fabricated_closes(client):
    initial=run()['actions'];a=post(client,inputs(*initial)).json()['state']
    s=post(client,inputs(*initial,command('feed',0),command('advance',60))).json()['state']
    assert s['positions']==a['positions'] and s['trades']==a['trades']
    assert s['instruments'][0]['last_quote_msc']<s['now_msc'] and not s['feed_online']

def test_shock_drawdown_latches_after_float_peak(client):
    s=post(client,inputs(command('select',0),command('mode',1),command('advance',60),scenario='shock')).json()['state']
    assert s['drawdown_latched'] and s['trades'] and s['accepted']<=32
    assert s['peak_cents']>s['day_start_cents']

def test_minimum_does_not_round_up(client):
    value=run();value['initial_cents']=100
    s=post(client,value).json()['state']
    assert s['accepted']==0 and s['last_decision']=='below_minimum_unit'

@pytest.mark.parametrize('value',[
 {'seed':True},{'seed':1.5},{'seed':-1},{'seed':10000},{'initial_cents':99},{'initial_cents':10000001},
 {'scenario':'broker'},{'account':'live'},{'risk_percent':99},{'quotes':[]},{'data_source':'broker'},
 inputs(command('mode',2)),inputs(command('mode',True)),inputs(command('advance',61)),inputs(command('advance',0)),
 inputs(command('select',10)),inputs(command('select',-1)),inputs(command('restart',1)),inputs(command('order_send')),
 {'actions':[command('restart')]*65}, {'actions':[command('advance',60)]*31}, {'actions':{}}, {'actions':[{'kind':'mode','value':1,'volume':100}]}
])
def test_bounded_non_sending_schema(client,value):assert post(client,value).status_code==422

@pytest.mark.parametrize('origin',['https://evil.example','null','http://testserver/path','http://testserver@evil.example','http://[broken',''])
def test_cross_origin_refuses(client,origin):
    assert client.post('/api/paper/evaluate',json={},headers={'Origin':origin}).status_code==403

def test_content_boundary(client):
    assert client.post('/api/paper/evaluate',content='{}',headers=ORIGIN).status_code==415
    assert client.post('/api/paper/evaluate',content='{"seed":1,"seed":2}',headers=dict(ORIGIN,**{'Content-Type':'application/json'})).status_code==422
    assert client.post('/api/paper/evaluate',content=' '*32769,headers=dict(ORIGIN,**{'Content-Type':'application/json'})).status_code==413
    assert client.put('/api/paper/evaluate',json={},headers=ORIGIN).status_code==405

def test_refused_native_command_is_not_success(client):
    assert post(client,inputs(command('discard_unknown'))).status_code==409

def test_archive_reopen_and_replay(kernel,tmp_path):
    path=tmp_path/'runs.sqlite3'
    with TestClient(create_paper_app(kernel,archive_path=path)) as client:
        saved=client.post('/api/paper/archive',json=run(),headers=ORIGIN)
        assert saved.status_code==200
        identity=saved.json()['id'];assert len(client.get('/api/paper/archive').json()['runs'])==1
        read=client.get('/api/paper/archive/'+identity);assert read.status_code==200 and read.json()['replay_verified']
        assert read.json()['result_sha256']==saved.json()['result_sha256']
    with TestClient(create_paper_app(kernel,archive_path=path)) as reopened:
        assert reopened.get('/api/paper/archive/'+identity).json()['replay_verified']

def test_archive_tamper_refused(client):
    identity=client.post('/api/paper/archive',json=run(),headers=ORIGIN).json()['id']
    with sqlite3.connect(client.db_path) as db:db.execute('UPDATE paper_runs SET result=? WHERE id=?',('{}',identity))
    assert client.get('/api/paper/archive/'+identity).status_code==503

def test_no_archive_routes_without_opt_in(kernel):
    with TestClient(create_paper_app(kernel)) as c:
        assert not c.get('/api/paper/config').json()['archive_available']
        assert c.get('/api/paper/archive').status_code==404
        assert c.post('/api/paper/archive',json={},headers=ORIGIN).status_code==404

def test_archive_capacity_no_eviction(client):
    for _ in range(32):assert client.post('/api/paper/archive',json={},headers=ORIGIN).status_code==200
    assert client.post('/api/paper/archive',json={},headers=ORIGIN).status_code==507
    assert len(client.get('/api/paper/archive').json()['runs'])==32

def test_security_headers_and_paths(client):
    r=client.get('/api/paper/config');assert r.headers['cache-control']=='no-store'
    assert "script-src 'self'" in r.headers['content-security-policy']
    assert r.json()['limits']['target_multiple']==16
    assert client.get('/assets/secret.py').status_code==404
    assert client.get('/api/paper/archive/not-an-id').status_code==404


def test_reconnect_is_not_fresh_exit_evidence(client):
    original=run()['actions']+[command('feed',0),command('advance',10),command('feed',1)]
    before=post(client,inputs(*original)).json()['state']
    after=post(client,inputs(*original,command('close_all'))).json()['state']
    assert after['positions']==before['positions'] and after['trades']==before['trades']
