"""Day-boundary and deferred capital facts through native subprocess and durable Paper API."""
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
def kernel(tmp_path_factory):return compile_kernel(tmp_path_factory.mktemp('day-kernel')/'kernel')
@pytest.fixture
def client(kernel,tmp_path):
 with TestClient(create_paper_app(kernel,archive_path=tmp_path/'archive.sqlite3',workspace_path=tmp_path/'workspace.sqlite3')) as c:yield c

def a(kind,value=0):return {'kind':kind,'value':value}
def run(*commands,**kwargs):return {'day_profile':'boundary_replay','execution_profile':'supplied_lifecycle','decision_profile':'multiframe_research','actions':list(commands),**kwargs}
def evaluate(client,data):
 r=client.post('/api/paper/evaluate',json=data,headers=ORIGIN);assert r.status_code==200,r.text;return r.json()
def arm(instrument=0):return [a('select',instrument),a('mode',1)]

def test_midday_install_blocks_without_fabricated_peak(client):
 s=evaluate(client,run(*arm(),a('advance',59)))['state']
 assert s['day_source']=='supplied_clock_fiction_not_broker' and s['day_profile']=='boundary_replay'
 assert not s['day_known'] and not s['day_coverage_known'] and s['accepted']==0 and not s['execution_orders'] and s['broker_day_key']==-1
 assert s['order_capability'] is False and s['broker_connected'] is False

def test_exact_boundary_does_not_arm_or_restore_old_request(client):
 s=evaluate(client,run(*arm(),a('advance',60),a('advance',1)))['state']
 assert s['day_known'] and s['day_coverage_known'] and s['broker_day_key']==1 and s['day_reason']==0
 assert s['day_start_cents']==s['equity_cents']==s['peak_cents']==100000
 assert s['requested_mode']=='Off' and s['selected']==-1 and not s['execution_orders']
 assert len(s['day_history'])==1 and not s['day_history'][0]['known']

@pytest.mark.parametrize('instrument',range(10))
def test_fresh_manual_request_after_boundary_all_instruments(client,instrument):
 s=evaluate(client,run(a('advance',60),*arm(instrument),a('advance',20)))['state']
 assert s['accepted']>0 and s['day_known'] and not s['clock_fault']
 assert all(o['instrument']==instrument for o in s['execution_orders'])
 assert len(s['positions'])+s['reserved_slots']<=5

@pytest.mark.parametrize('kind',['day_clock','feed'])
def test_outage_crossing_midnight_never_infers_reset(client,kind):
 s=evaluate(client,run(a('advance',59),a(kind,0),a('advance',2),a(kind,1),*arm(),a('advance',10)))['state']
 assert not s['day_known'] and not s['day_coverage_known'] and s['broker_day_key']==-1 and not s['day_history'] and s['accepted']==0

@pytest.mark.parametrize('fault',range(1,6))
def test_disputed_mapping_stale_future_and_clock_jumps_fail_closed(client,fault):
 s=evaluate(client,run(a('advance',59),a('day_fault_next',fault),a('advance',1),a('advance',10),*arm(),a('advance',1)))['state']
 assert s['clock_fault'] and not s['day_known'] and not s['day_history'] and not s['accepted'] and s['day_reason']==5

def test_same_day_restart_retains_risk_and_revokes_coverage(client):
 data=run(a('advance',60),*arm(),a('execution_fault_next',3),a('advance',20));before=evaluate(client,data)['state']
 assert before['pending_id'] and before['reserved_risk_cents']>0
 data['actions']+=[a('restart'),*arm(),a('advance',10)];s=evaluate(client,data)['state']
 for key in ('cash_cents','day_start_cents','peak_cents','reserved_risk_cents','reserved_slots','pending_id','target_latched','drawdown_latched'):assert s[key]==before[key]
 assert not s['day_known'] and not s['day_coverage_known'] and s['day_reason']==4 and s['accepted']==before['accepted']

@pytest.mark.parametrize('kind',['report_deposit','report_withdrawal'])
def test_capital_reports_segregated_without_unapproved_policy(client,kind):
 base=run(a('advance',60));before=evaluate(client,base)['state'];base['actions']+=[a(kind,1000)];s=evaluate(client,base)['state']
 for key in ('cash_cents','equity_cents','day_start_cents','peak_cents','realised_cents','day_realised_cents','target_cents'):assert s[key]==before[key]
 assert s['cash_policy_hold'] and not s['day_known'] and len(s['cash_reports'])==1 and s['cash_reports'][0]['cents']==1000
 base['actions']+=[a('restart'),*arm(),a('advance',10)];s=evaluate(client,base)['state']
 assert s['cash_policy_hold'] and not s['day_known'] and not s['execution_orders']

def test_clock_loss_does_not_disable_open_position_management(client):
 data=run(a('advance',60),*arm(),a('advance',20));before=evaluate(client,data)['state'];assert before['positions']
 data['actions']+=[a('day_clock',0),a('audit_fault'),a('storage_fault'),a('select',9),a('advance',60),a('advance',60)]
 s=evaluate(client,data)['state'];assert s['trades'] and not s['day_known'] and s['accepted']==before['accepted']

@pytest.mark.parametrize('profile',['real',None,1,True,{}])
def test_invalid_day_profiles(client,profile):
 assert client.post('/api/paper/evaluate',json={'day_profile':profile},headers=ORIGIN).status_code==422

def test_day_profile_requires_lifecycle_and_commands_require_day_profile(client):
 assert client.post('/api/paper/evaluate',json={'day_profile':'boundary_replay'},headers=ORIGIN).status_code==422
 assert client.post('/api/paper/evaluate',json={'execution_profile':'supplied_lifecycle','actions':[a('day_clock',0)]},headers=ORIGIN).status_code==422
 assert 'day_profile' not in evaluate(client,{'actions':[]})['state']

@pytest.mark.parametrize('command',[a('day_clock',2),a('day_fault_next',0),a('day_fault_next',6),a('report_deposit',0),a('report_withdrawal',10000001),a('report_deposit',True)])
def test_strict_command_bounds(client,command):
 assert client.post('/api/paper/evaluate',json=run(command),headers=ORIGIN).status_code==422

def test_archive_replays_complete_day_and_segregated_fact_exactly(client):
 data=run(a('advance',60),a('report_deposit',1000));before=evaluate(client,data)
 saved=client.post('/api/paper/archive',json=data,headers=ORIGIN);assert saved.status_code==200
 after=client.get('/api/paper/archive/'+saved.json()['id']).json();assert after['result_sha256']==before['result_sha256'] and after['replay_verified']

def test_durable_recovery_retains_daily_facts_not_authority(kernel,tmp_path):
 path=tmp_path/'day.sqlite3'
 with TestClient(create_paper_app(kernel,workspace_path=path)) as c:
  created=c.post('/api/paper/workspaces',json={'request_id':uuid4().hex,**run()},headers=ORIGIN)
  # Workspace creation never accepts an actions field.
  assert created.status_code==422
  payload=run();payload.pop('actions');payload['request_id']=uuid4().hex
  before=c.post('/api/paper/workspaces',json=payload,headers=ORIGIN).json();identity=before['workspace']['id']
  body={'request_id':uuid4().hex,'expected_revision':0,'actions':[a('advance',60),a('report_withdrawal',2500)]}
  before=c.post(f'/api/paper/workspace/{identity}/commands',json=body,headers=ORIGIN).json()
  assert c.post(f'/api/paper/workspace/{identity}/commands',json={**body,'day_profile':'legacy'},headers=ORIGIN).status_code==422
 with TestClient(create_paper_app(kernel,workspace_path=path)) as c:
  after=c.get('/api/paper/workspace/'+identity).json()
  for key in ('cash_cents','day_start_cents','peak_cents','cash_reports','withdrawals_reported_cents','cash_policy_hold','day_history','broker_day_key'):assert after['state'][key]==before['state'][key]
  assert after['state']['requested_mode']=='Off' and after['state']['selected']==-1 and not after['state']['day_known']
  duplicate=c.post(f'/api/paper/workspace/{identity}/commands',json=body,headers=ORIGIN).json();assert duplicate['receipt']['duplicate'] and duplicate['state']==after['state']
