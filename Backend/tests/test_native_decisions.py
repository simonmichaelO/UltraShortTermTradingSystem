"""Native research decision path through API, archive and durable-workspace routes."""
from pathlib import Path
import sys
from uuid import uuid4
from fastapi.testclient import TestClient
import pytest
from app.paper_system import create_paper_app

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel
ORIGIN={'Origin':'http://testserver'}

@pytest.fixture(scope='module')
def kernel(tmp_path_factory):return compile_kernel(tmp_path_factory.mktemp('decisions-kernel')/'kernel')
@pytest.fixture
def client(kernel,tmp_path):
    with TestClient(create_paper_app(kernel,archive_path=tmp_path/'archive.sqlite3',workspace_path=tmp_path/'workspace.sqlite3')) as c:
        c.workspace_path=tmp_path/'workspace.sqlite3';yield c

def action(kind,value=0):return {'kind':kind,'value':value}
def experiment(*commands,**kwargs):return {'decision_profile':'multiframe_research','actions':list(commands),**kwargs}
def run(instrument=0):return experiment(action('select',instrument),action('mode',1),action('advance',20))
def evaluate(client,data):
    r=client.post('/api/paper/evaluate',json=data,headers=ORIGIN);assert r.status_code==200,r.text;return r.json()

def test_hierarchy_closed_history_and_provenance(client):
    s=evaluate(client,run())['state']
    assert s['decision_profile']=='multiframe_research' and s['win_probability'] is None
    assert s['history_source']=='supplied_fiction_24h_M1_fixture' and len(s['decision_instruments'])==10
    assert s['accepted']>0 and s['order_capability'] is False and s['broker_connected'] is False
    v=s['decision_instruments'][0]
    assert v['h1_known'] and v['h1_bias']==1 and v['strategy']==1
    assert [f['width_msc'] for f in v['frames']]==[60000,180000,300000,3600000]
    assert [f['closed'] for f in v['frames']]==[32,32,32,24]
    assert v['mean']==9987 and v['mad']==7 and v['roundtrip_cost_unit']==7
    assert all(f['last_end_msc']==s['history_origin_msc'] for f in v['frames'])
    assert all(v['strategy']==1 for v in s['position_strategies'])

@pytest.mark.parametrize('instrument',range(10))
def test_one_selected_entry_instrument_all_ten_analyzed(client,instrument):
    s=evaluate(client,run(instrument))['state']
    assert s['accepted']>0
    assert all(i['instrument']==instrument for i in s['intents'])
    assert all(len(v['frames'])==4 and v['frames'][2]['closed']>=6 for v in s['decision_instruments'])

@pytest.mark.parametrize('scenario',['trend','range','shock','spread'])
def test_profiles_preserve_non_sending_contract(client,scenario):
    s=evaluate(client,experiment(action('select',0),action('mode',1),action('advance',60),scenario=scenario))['state']
    assert s['win_probability'] is None and s['accepted']+s['refused']==s['evaluated']
    assert len(s['positions'])<=5 and s['intent_count']<=32
    assert all(f['last_end_msc']<=s['history_origin_msc']+s['now_msc'] for v in s['decision_instruments'] for f in v['frames'])
    if scenario=='shock':assert s['drawdown_latched'] and s['trades']

def test_forming_bar_cannot_rewrite_M5_statistics(client):
    data=run();before=evaluate(client,data)['state'];data['actions'].append(action('advance',60));after=evaluate(client,data)['state']
    a,b=before['decision_instruments'][0],after['decision_instruments'][0]
    assert b['frames'][0]['last_end_msc']>a['frames'][0]['last_end_msc']
    for field in ['structure_high','structure_low','mean','mad','atr','net_move','path']:assert a[field]==b[field],field
    assert sum(v['samples'] for v in b['strategy_outcomes'])==len(after['trades'])
    assert sum(v['net_cents'] for v in b['strategy_outcomes'])==sum(t['pnl_cents'] for t in after['trades'])

def test_gap_and_restart_do_not_reseed_research_history(client):
    base=run();before=evaluate(client,base)['state']
    base['actions'] += [action('feed',0),action('advance',10),action('feed',1),action('mode',1),action('advance',10)]
    after=evaluate(client,base)['state']
    assert after['accepted']==before['accepted'] and after['last_decision']=='frame_warmup_gap'
    assert after['decision_instruments'][0]['frames'][2]['closed']==0
    data=run();data['actions'] += [action('restart'),action('select',0),action('mode',1),action('advance',10)]
    restarted=evaluate(client,data)['state']
    assert restarted['accepted']==before['accepted'] and restarted['decision_instruments'][0]['gate']=='frame_warmup_gap'

def test_risk_faults_and_day_proof_take_precedence(client):
    s=evaluate(client,experiment(action('select',0),action('mode',1),action('unverify_day'),action('advance',20)))['state']
    assert s['accepted']==0 and s['last_decision']=='day_unverified'
    s=evaluate(client,experiment(action('select',0),action('mode',1),action('audit_fault'),action('advance',20)))['state']
    assert s['accepted']==0 and s['last_decision']=='audit_fault'

def test_unknown_stays_reserved_and_not_filled(client):
    s=evaluate(client,experiment(action('select',0),action('mode',1),action('unknown_next'),action('advance',20)))['state']
    assert s['pending_id'] and s['reserved_risk_cents']>0 and not s['positions']
    assert s['accepted']==0 and len(s['intents'])==1
    assert all(v['samples']==0 for d in s['decision_instruments'] for v in d['strategy_outcomes'])

def test_baseline_compatibility_remains_explicit(client):
    s=evaluate(client,{**run(),'decision_profile':'baseline'})['state']
    assert 'decision_instruments' not in s and s['accepted']==7

@pytest.mark.parametrize('profile',['live',None,True,{'name':'baseline'}])
def test_invalid_or_claimed_probability_inputs_refused(client,profile):
    assert client.post('/api/paper/evaluate',json={'decision_profile':profile},headers=ORIGIN).status_code==422
    assert client.post('/api/paper/evaluate',json={**run(),'win_probability':0.99},headers=ORIGIN).status_code==422

def test_research_archive_rebuild_is_exact(client):
    data=run();result=evaluate(client,data)
    saved=client.post('/api/paper/archive',json=data,headers=ORIGIN);assert saved.status_code==200
    archived=client.get('/api/paper/archive/'+saved.json()['id']).json()
    assert archived['replay_verified'] and archived['result_sha256']==result['result_sha256']
    assert archived['experiment']['decision_profile']=='multiframe_research'

def test_durable_recovery_retains_attribution_but_not_frame_authority(kernel,tmp_path):
    path=tmp_path/'research-workspace.sqlite3'
    with TestClient(create_paper_app(kernel,workspace_path=path)) as c:
        current=c.post('/api/paper/workspaces',json={'request_id':uuid4().hex,'decision_profile':'multiframe_research'},headers=ORIGIN).json()
        identity=current['workspace']['id'];body={'request_id':uuid4().hex,'expected_revision':0,'actions':run()['actions']+[action('advance',60)]}
        before=c.post('/api/paper/workspace/'+identity+'/commands',json=body,headers=ORIGIN).json()
        assert before['state']['trades']
    with TestClient(create_paper_app(kernel,workspace_path=path)) as c:
        after=c.get('/api/paper/workspace/'+identity).json()
        assert after['state']['requested_mode']=='Off' and after['state']['selected']==-1
        assert after['state']['positions']==before['state']['positions'] and after['state']['trades']==before['state']['trades']
        assert after['state']['decision_instruments'][0]['frames'][2]['closed']==0
        assert after['state']['decision_instruments'][0]['strategy_outcomes']==before['state']['decision_instruments'][0]['strategy_outcomes']
        duplicate=c.post('/api/paper/workspace/'+identity+'/commands',json=body,headers=ORIGIN).json()
        assert duplicate['receipt']['duplicate'] and duplicate['state']['requested_mode']=='Off'

def test_workspace_model_immutable_in_commands(client):
    created=client.post('/api/paper/workspaces',json={'request_id':uuid4().hex,'decision_profile':'multiframe_research'},headers=ORIGIN).json()
    body={'request_id':uuid4().hex,'expected_revision':0,'actions':[action('mode',1)],'decision_profile':'baseline'}
    assert client.post('/api/paper/workspace/'+created['workspace']['id']+'/commands',json=body,headers=ORIGIN).status_code==422
