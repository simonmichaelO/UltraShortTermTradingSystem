"""Supplied lifecycle via actual native subprocess, API, immutable workspace and durable replay."""
from pathlib import Path
import sys
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.paper_system import create_paper_app
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel
ORIGIN={'Origin':'http://testserver'}
@pytest.fixture(scope='module')
def kernel(tmp_path_factory):return compile_kernel(tmp_path_factory.mktemp('execution-kernel')/'kernel')
@pytest.fixture
def client(kernel,tmp_path):
 with TestClient(create_paper_app(kernel,archive_path=tmp_path/'archive.sqlite3',workspace_path=tmp_path/'workspace.sqlite3')) as c:yield c

def a(kind,value=0):return {'kind':kind,'value':value}
def run(*actions,**kwargs):return {'execution_profile':'supplied_lifecycle','decision_profile':'multiframe_research','actions':[a('select',0),a('mode',1),*actions],**kwargs}
def evaluate(client,data):
 r=client.post('/api/paper/evaluate',json=data,headers=ORIGIN);assert r.status_code==200,r.text;return r.json()
def conserved(s):
 for o in s['execution_orders']:assert o['units']==o['filled']+o['remaining']+o['retired']
 assert len(s['positions'])+s['reserved_slots']<=5
 assert s['order_capability'] is False and s['broker_connected'] is False
 assert s['execution_source']=='bounded_private_fiction_not_broker'

@pytest.mark.parametrize('instrument',range(10))
def test_all_instruments_selected_only(client,instrument):
 data=run(a('execution_fault_next',1),a('advance',20));data['actions'][0]=a('select',instrument)
 s=evaluate(client,data)['state'];conserved(s)
 assert s['execution_orders'] and s['execution_fills'] and not s['execution_fault']
 assert all(o['instrument']==instrument for o in s['execution_orders'])
 assert all(f['instrument']==instrument for f in s['execution_fills'])
 assert all(v['strategy']==1 for v in s['position_strategies'])

@pytest.mark.parametrize('decision',['baseline','multiframe_research'])
@pytest.mark.parametrize('scenario',['trend','range','shock','spread'])
def test_profiles_bounded_and_non_sending(client,decision,scenario):
 s=evaluate(client,run(a('advance',60),decision_profile=decision,scenario=scenario))['state'];conserved(s)
 assert s['evaluated']==s['accepted']+s['refused'] and len(s['execution_orders'])<=16 and len(s['execution_operations'])<=64 and len(s['execution_fills'])<=32
 if decision=='multiframe_research':
  assert sum(v['samples'] for d in s['decision_instruments'] for v in d['strategy_outcomes'])==len(s['trades'])
  assert sum(v['net_cents'] for d in s['decision_instruments'] for v in d['strategy_outcomes'])==sum(t['pnl_cents'] for t in s['trades'])

def test_request_receipt_not_fill(client):
 data=run(a('hold_venue',1),a('advance',10));s=evaluate(client,data)['state'];conserved(s)
 assert s['execution_orders'][0]['state']==0 and s['execution_operations'][0]['state']==0 and not s['positions'] and s['cash_cents']==100000 and s['reserved_risk_cents']>0
 data['actions']+=[a('observe_fiction',1)];s=evaluate(client,data)['state']
 assert s['execution_orders'][0]['state']==1 and s['execution_operations'][0]['state']==1 and not s['positions']

def test_partial_then_cancel_conserves_fees_reserves_and_quantity(client):
 data=run(a('execution_fault_next',1),a('advance',11));partial=evaluate(client,data)['state'];conserved(partial)
 o=partial['execution_orders'][0];assert o['state']==2 and o['filled'] and o['remaining'] and partial['reserved_slots']==1
 assert partial['cash_cents']==100000-2*o['filled']
 data['actions']+=[a('cancel_pending',1)];requested=evaluate(client,data)['state'];assert requested['reserved_risk_cents']==partial['reserved_risk_cents'] and requested['execution_orders'][0]['state']==3
 data['actions']+=[a('mode',0),a('advance',1)];s=evaluate(client,data)['state'];conserved(s)
 assert s['execution_orders'][0]['state']==5 and s['execution_orders'][0]['retired']==o['remaining'] and s['reserved_risk_cents']==0

def test_partial_cancel_fill_race_preserves_exposure(client):
 data=run(a('execution_fault_next',1),a('advance',11),a('execution_fault_next',4),a('cancel_pending',1),a('mode',0),a('advance',1))
 s=evaluate(client,data)['state'];conserved(s)
 assert s['execution_orders'][0]['state']==4 and len(s['execution_fills'])==2 and len(s['positions'])==2
 assert s['execution_operations'][-1]['outcome']==2 and s['reserved_risk_cents']==0

def test_unknown_submit_cannot_be_discarded_as_never_sent(client):
 data=run(a('execution_fault_next',3),a('advance',20));s=evaluate(client,data)['state'];conserved(s)
 assert s['pending_id']==1 and s['reserved_risk_cents']>0 and not s['execution_fills']
 refused=client.post('/api/paper/evaluate',json={**data,'actions':data['actions']+[a('discard_unknown')]},headers=ORIGIN);assert refused.status_code==409
 data['actions']+=[a('restart'),a('observe_fiction',1)];s=evaluate(client,data)['state']
 assert s['requested_mode']=='Off' and s['selected']==-1 and s['context']==2 and s['execution_orders'][0]['context']==1 and not s['pending_id'] and s['reserved_risk_cents']>0
 data['actions']+=[a('advance',1)];s=evaluate(client,data)['state'];assert s['execution_orders'][0]['state']==5 and not s['reserved_risk_cents']

def test_lost_cancel_requires_explicit_fiction_observation(client):
 data=run(a('execution_fault_next',1),a('advance',11),a('execution_fault_next',5),a('cancel_pending',1),a('mode',0),a('advance',1));s=evaluate(client,data)['state']
 assert s['execution_orders'][0]['uncertain'] and s['reserved_risk_cents']>0 and s['pending_id']==1
 data['actions']+=[a('observe_fiction',1)];s=evaluate(client,data)['state'];conserved(s)
 assert s['execution_orders'][0]['state']==5 and s['reserved_risk_cents']==0 and s['pending_id']==0

def test_overslip_not_erased_and_management_independent(client):
 data=run(a('execution_fault_next',6),a('advance',11));before=evaluate(client,data)['state']
 assert before['execution_fault'] and len(before['execution_fills'])==1
 data['actions']+=[a('mode',0),a('select',9),a('audit_fault'),a('storage_fault'),a('advance',60)]
 after=evaluate(client,data)['state'];conserved(after)
 assert len(after['execution_orders'])==1 and after['execution_fault'] and after['trades']

def test_amend_request_separate_from_observation(client):
 data=run(a('hold_venue',1),a('advance',10),a('observe_fiction',1));before=evaluate(client,data)['state']
 data['actions']+=[a('amend_pending',1)];requested=evaluate(client,data)['state']
 assert requested['execution_orders'][0]['effective_trigger']==before['execution_orders'][0]['effective_trigger']
 assert requested['reserved_risk_cents']==before['reserved_risk_cents'] and requested['execution_operations'][-1]['state']==0
 data['actions']+=[a('observe_fiction',1)];after=evaluate(client,data)['state']
 assert after['execution_orders'][0]['effective_trigger']==before['execution_orders'][0]['effective_trigger']-1 and after['reserved_risk_cents']<before['reserved_risk_cents']
 assert after['execution_orders'][0]['stop']==before['execution_orders'][0]['stop']

@pytest.mark.parametrize('value',['live',None,1,True,{}])
def test_strict_profile(client,value):
 assert client.post('/api/paper/evaluate',json={'execution_profile':value},headers=ORIGIN).status_code==422
@pytest.mark.parametrize('action',[a('cancel_pending',0),a('observe_fiction',17),a('execution_fault_next',7),a('hold_venue',2),a('retry_rejected',True)])
def test_command_bounds(client,action):
 assert client.post('/api/paper/evaluate',json=run(action),headers=ORIGIN).status_code==422

def test_new_commands_require_explicit_execution_profile(client):
 assert client.post('/api/paper/evaluate',json={'actions':[a('hold_venue',1)]},headers=ORIGIN).status_code==422
 assert 'execution_orders' not in evaluate(client,{'actions':[]})['state']

def test_archive_exact_replay(client):
 data=run(a('execution_fault_next',1),a('advance',11));r=evaluate(client,data)
 saved=client.post('/api/paper/archive',json=data,headers=ORIGIN);assert saved.status_code==200
 after=client.get('/api/paper/archive/'+saved.json()['id']).json();assert after['result_sha256']==r['result_sha256'] and after['replay_verified']

def test_durable_unknown_recovery_duplicates_and_immutable_profile(kernel,tmp_path):
 path=tmp_path/'execution.sqlite3'
 with TestClient(create_paper_app(kernel,workspace_path=path)) as c:
  create=c.post('/api/paper/workspaces',json={'request_id':uuid4().hex,'execution_profile':'supplied_lifecycle','decision_profile':'multiframe_research'},headers=ORIGIN).json();identity=create['workspace']['id']
  body={'request_id':uuid4().hex,'expected_revision':0,'actions':run(a('execution_fault_next',3),a('advance',20))['actions']}
  before=c.post(f'/api/paper/workspace/{identity}/commands',json=body,headers=ORIGIN).json();assert before['state']['pending_id']==1
  refused=c.post(f'/api/paper/workspace/{identity}/commands',json={**body,'execution_profile':'immediate'},headers=ORIGIN);assert refused.status_code==422
 with TestClient(create_paper_app(kernel,workspace_path=path)) as c:
  after=c.get('/api/paper/workspace/'+identity).json();conserved(after['state'])
  for field in ['reserved_risk_cents','reserved_slots','pending_id','cash_cents','execution_fills']:assert after['state'][field]==before['state'][field]
  assert after['state']['requested_mode']=='Off' and after['state']['selected']==-1 and after['state']['execution_orders'][0]['uncertain']
  duplicate=c.post(f'/api/paper/workspace/{identity}/commands',json=body,headers=ORIGIN).json();assert duplicate['receipt']['duplicate'] and duplicate['state']==after['state']
  journal=c.get(f'/api/paper/workspace/{identity}/journal').json();assert journal


def test_rejected_setup_one_explicit_retry(client):
 data=run(a('execution_fault_next',2),a('advance',11));s=evaluate(client,data)['state']
 assert len(s['execution_orders'])==1 and s['execution_orders'][0]['state']==6 and s['reserved_risk_cents']==0
 data['actions']+=[a('execution_fault_next',2),a('retry_rejected',1)];s=evaluate(client,data)['state']
 assert len(s['execution_orders'])==2 and s['execution_orders'][1]['retry_parent']==1 and s['execution_orders'][0]['retry_used']
 data['actions']+=[a('advance',1)];s=evaluate(client,data)['state'];assert s['execution_orders'][1]['state']==6
 for identity in (1,2):
  refused=client.post('/api/paper/evaluate',json={**data,'actions':data['actions']+[a('retry_rejected',identity)]},headers=ORIGIN);assert refused.status_code==409
