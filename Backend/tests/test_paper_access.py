"""Disposable local-operator credentials only; actual native Paper API underneath access checks."""
from pathlib import Path
import os
import sqlite3
import sys
from uuid import uuid4
import pyotp
import pytest
from fastapi.testclient import TestClient
from app.paper_system import create_paper_app
from app.security.paper_access import PaperAccess, AccessError, provision, AUDIT_LIMIT, FRESH_TTL, IDLE_TTL, SESSION_TTL
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel
USER='fixture-operator'
PASSWORD='disposable-fixture-passphrase-123'
SECRET='JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP'
ORIGIN='https://paper.test'
HEAD={'Origin':ORIGIN}
class Clock:
 def __init__(self):self.value=1800000000
 def __call__(self):return self.value
 def advance(self,seconds=30):self.value+=seconds
@pytest.fixture(scope='module')
def kernel(tmp_path_factory):return compile_kernel(tmp_path_factory.mktemp('access-kernel')/'kernel')
@pytest.fixture
def secured(kernel,tmp_path):
 clock=Clock();files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET)
 access=PaperAccess(files['database'],files['key_file'],ORIGIN,clock=clock)
 app=create_paper_app(kernel,archive_path=tmp_path/'archive.sqlite3',workspace_path=tmp_path/'workspace.sqlite3',access=access)
 with TestClient(app,base_url=ORIGIN,client=('127.0.0.1',31415)) as client:
  client.access=access;client.clock=clock;client.files=files;client.root=tmp_path
  yield client

def otp(client):return pyotp.TOTP(SECRET).at(client.clock.value)
def password_step(c,username=USER,password=PASSWORD):return c.post('/api/paper/access/login',json={'username':username,'password':password},headers=HEAD)
def login(c):
 first=password_step(c);assert first.status_code==200,first.text
 result=c.post('/api/paper/access/verify',json={'challenge':first.json()['challenge'],'code':otp(c)},headers=HEAD);assert result.status_code==200,result.text
 c.csrf=result.json()['csrf'];return result

def post(c,path,data,**headers):return c.post('/api/paper/'+path,json=data,headers={**HEAD,'X-Paper-CSRF':c.csrf,**headers})
def workspace(c):
 r=post(c,'workspaces',{'request_id':uuid4().hex,'execution_profile':'supplied_lifecycle','decision_profile':'multiframe_research'});assert r.status_code==200,r.text;return r.json()
def command(c,current,*actions,key=None):
 return post(c,f"workspace/{current['workspace']['id']}/commands",{'request_id':key or uuid4().hex,'expected_revision':current['workspace']['revision'],'actions':list(actions)})
def a(kind,value=0):return {'kind':kind,'value':value}

def test_no_http_enrollment_or_default_operator(secured):
 c=secured;s=c.get('/api/paper/access/status');assert s.json()=={'enabled':True,'authenticated':False,'profile':'local_operator'}
 for path in ('config','storage','workspaces','archive','workspace/'+'a'*32,'workspace/'+'a'*32+'/journal','access/history'):
  assert c.get('/api/paper/'+path).status_code==401
 for path in ('evaluate','workspaces','archive','access/enroll','workspace/'+'a'*32+'/commands'):
  assert c.post('/api/paper/'+path,json={},headers=HEAD).status_code==401

def test_password_is_not_a_session_and_cookie_is_hardened(secured):
 c=secured;first=password_step(c);assert first.status_code==200 and first.json()['second_factor_required']
 assert c.get('/api/paper/config').status_code==401
 r=c.post('/api/paper/access/verify',json={'challenge':first.json()['challenge'],'code':otp(c)},headers=HEAD)
 assert r.status_code==200
 cookie=r.headers['set-cookie'];assert 'HttpOnly' in cookie and 'Secure' in cookie and 'SameSite=strict' in cookie and 'Path=/' in cookie and cookie.startswith('__Host-')
 assert 'token' not in r.json() and c.get('/api/paper/config').json()['operator_access'] is True
 assert "frame-ancestors 'none'" in r.headers['content-security-policy'] and r.headers['x-frame-options']=='DENY'

def test_real_native_workspace_behind_login_and_csrf(secured):
 c=secured;login(c);w=workspace(c)
 result=command(c,w,a('select',0),a('mode',1),a('advance',20));assert result.status_code==200,result.text
 s=result.json()['state'];assert s['accepted']>0 and s['positions'] and s['order_capability'] is False and s['broker_connected'] is False
 assert c.get('/api/paper/workspace/'+w['workspace']['id']+'/journal').status_code==200

def test_stale_freshness_denies_before_commit_but_off_and_management_remain_available(secured):
 c=secured;login(c);w=workspace(c);current=command(c,w,a('select',0),a('mode',1),a('advance',20)).json()
 c.clock.advance(FRESH_TTL);key=uuid4().hex
 refused=command(c,current,a('mode',1),key=key);assert refused.status_code==428
 assert c.get('/api/paper/workspace/'+current['workspace']['id']).json()['workspace']['revision']==current['workspace']['revision']
 off=command(c,current,a('mode',0),a('advance',60));assert off.status_code==200 and off.json()['state']['trades']
 c.clock.advance(30);assert post(c,'access/reauthenticate',{'code':otp(c)}).status_code==200
 current=off.json();accepted=command(c,current,a('mode',1),key=key);assert accepted.status_code==200
 duplicate=command(c,current,a('mode',1),key=key);assert duplicate.status_code==200 and duplicate.json()['receipt']['duplicate']

def test_csrf_missing_wrong_and_duplicate_never_apply(secured):
 c=secured;login(c)
 for headers in (HEAD,{**HEAD,'X-Paper-CSRF':'wrong'},[('Origin',ORIGIN),('X-Paper-CSRF',c.csrf),('X-Paper-CSRF',c.csrf)]):
  assert c.post('/api/paper/workspaces',json={'request_id':uuid4().hex},headers=headers).status_code==403
 assert c.get('/api/paper/workspaces').json()['workspaces']==[]

@pytest.mark.parametrize('origin',['https://evil.test','null','http://paper.test',ORIGIN+'/path'])
def test_cross_origin_signin_and_commands_refused(secured,origin):
 c=secured;assert c.post('/api/paper/access/login',json={'username':USER,'password':PASSWORD},headers={'Origin':origin}).status_code==403
 login(c);assert c.post('/api/paper/workspaces',json={},headers={'Origin':origin,'X-Paper-CSRF':c.csrf}).status_code==403
 assert c.get('/api/paper/access/status',headers={'Origin':origin}).status_code==403

def test_missing_origin_wrong_host_duplicate_cookie_and_bearer_not_accepted(secured):
 c=secured;assert c.post('/api/paper/access/login',json={'username':USER,'password':PASSWORD}).status_code==403
 assert c.get('/api/paper/access/status',headers={'Host':'evil.test'}).status_code==403
 login(c);token=c.cookies.get(c.access.cookie)
 assert c.get('/api/paper/config',headers={'Cookie':f'{c.access.cookie}={token}; {c.access.cookie}={token}'}).status_code==401
 c.cookies.clear();assert c.get('/api/paper/config',headers={'Authorization':'Bearer '+token}).status_code==401

@pytest.mark.parametrize('field,value',[('password',17),('password','short'),('username',True),('username','<script>')])
def test_strict_login_input(secured,field,value):
 c=secured;data={'username':USER,'password':PASSWORD};data[field]=value
 assert c.post('/api/paper/access/login',json=data,headers=HEAD).status_code==422

def test_duplicate_json_keys_and_oversized_auth_inputs_refused(secured):
 c=secured;h={**HEAD,'Content-Type':'application/json'}
 assert c.post('/api/paper/access/login',content='{"username":"fixture-operator","username":"x","password":"'+PASSWORD+'"}',headers=h).status_code==422
 assert c.post('/api/paper/access/login',content='x'*32769,headers=h).status_code==413

def test_totp_replay_challenge_expiry_and_five_failures(secured):
 c=secured;login(c)
 second=password_step(c).json()['challenge'];r=c.post('/api/paper/access/verify',json={'challenge':second,'code':otp(c)},headers=HEAD);assert r.status_code==401
 for _ in range(4):assert c.post('/api/paper/access/verify',json={'challenge':second,'code':'000000'},headers=HEAD).status_code==401
 c.clock.advance(30);assert c.post('/api/paper/access/verify',json={'challenge':second,'code':otp(c)},headers=HEAD).status_code==401
 new=password_step(c).json()['challenge'];c.clock.advance(180);assert c.post('/api/paper/access/verify',json={'challenge':new,'code':otp(c)},headers=HEAD).status_code==401

def test_password_rate_limit_is_persisted(secured):
 c=secured
 for _ in range(10):assert password_step(c,password='wrong-fixture-passphrase').status_code==401
 assert password_step(c).status_code==429
 with sqlite3.connect(c.files['database']) as db:assert db.execute("SELECT count FROM budgets WHERE kind='password'").fetchone()[0]==11
 c.clock.advance(60);assert password_step(c).status_code==200

def test_unknown_username_and_wrong_password_indistinguishable(secured):
 c=secured;one=password_step(c,username='nobody',password='wrong-fixture-passphrase');two=password_step(c,password='wrong-fixture-passphrase')
 assert one.status_code==two.status_code==401 and one.json()==two.json()

def test_logout_revokes_server_session_not_just_cookie(secured):
 c=secured;login(c);token=c.cookies.get(c.access.cookie);assert post(c,'access/logout',{}).json()['revoked']
 assert c.get('/api/paper/config',headers={'Cookie':f'{c.access.cookie}={token}'}).status_code==401
 assert c.get('/api/paper/access/status').json()['authenticated'] is False

@pytest.mark.parametrize('elapsed',[IDLE_TTL,SESSION_TTL])
def test_idle_and_absolute_expiry(secured,elapsed):
 c=secured;login(c)
 if elapsed==SESSION_TTL:
  for _ in range(3):c.clock.advance(500);assert c.get('/api/paper/config').status_code==200
  c.clock.advance(300)
 else:c.clock.advance(elapsed)
 assert c.get('/api/paper/config').status_code==401

def test_security_clock_backwards_blocks_instead_of_renewing(secured):
 c=secured;login(c);c.clock.value-=1
 assert c.get('/api/paper/config').status_code==503
 assert c.get('/api/paper/access/status').status_code==503

def test_authenticator_encrypted_and_tokens_not_stored_plaintext(secured):
 c=secured;login(c);token=c.cookies.get(c.access.cookie)
 raw=c.files['database'].read_bytes();assert SECRET.encode() not in raw and PASSWORD.encode() not in raw and token.encode() not in raw and c.csrf.encode() not in raw
 with sqlite3.connect(c.files['database']) as db:
  row=db.execute('SELECT password_hash,otp_cipher FROM owner').fetchone();assert row[0].startswith('$argon2id$') and isinstance(row[1],bytes)
 history=c.get('/api/paper/access/history').json()['events'];assert any(e['event']=='session_created' for e in history)
 assert PASSWORD not in str(history) and SECRET not in str(history)

def test_audit_full_blocks_new_entry_but_allows_logout_and_off(secured):
 c=secured;login(c);w=workspace(c)
 with sqlite3.connect(c.files['database']) as db:
  count=db.execute('SELECT count(*) FROM audit').fetchone()[0]
  db.executemany('INSERT INTO audit(at,event) VALUES (?,?)',[(c.clock.value,'fixture_capacity')]*(AUDIT_LIMIT-count))
 assert command(c,w,a('mode',1)).status_code==503
 assert command(c,w,a('mode',0)).status_code==200
 r=post(c,'access/logout',{});assert r.status_code==200 and r.json()['revoked'] and not r.json()['security_audit_recorded']
 assert c.get('/api/paper/config').status_code==401

def test_security_store_loss_never_creates_empty_replacement_or_anonymous_fallback(secured):
 c=secured;login(c);backup=c.files['database'].with_suffix('.held');c.files['database'].rename(backup)
 assert c.get('/api/paper/config').status_code==503 and not c.files['database'].exists()
 backup.rename(c.files['database'])

def test_no_second_security_writer_and_no_missing_or_wrong_key(tmp_path):
 files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET);clock=Clock();first=PaperAccess(files['database'],files['key_file'],ORIGIN,clock=clock)
 try:
  with pytest.raises(BlockingIOError):PaperAccess(files['database'],files['key_file'],ORIGIN,clock=clock)
 finally:first.close()
 other=tmp_path/'security'/'wrong.key';other.write_bytes(os.urandom(32));other.chmod(0o600)
 with pytest.raises(ValueError,match='key mismatch'):PaperAccess(files['database'],other,ORIGIN,clock=clock)
 with pytest.raises(FileNotFoundError):PaperAccess(files['database'],other.with_name('missing'),ORIGIN,clock=clock)

@pytest.mark.parametrize('origin',['http://example.test','http://localhost','https://paper.test/','https://a:b@paper.test','https://paper.test?x=1'])
def test_invalid_security_origins_fail_closed(tmp_path,origin):
 files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET)
 with pytest.raises(ValueError):PaperAccess(files['database'],files['key_file'],origin)

def test_permissive_permissions_symlink_and_reprovision_refused(tmp_path):
 files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET)
 with pytest.raises(FileExistsError):provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET)
 files['key_file'].chmod(0o640)
 with pytest.raises(RuntimeError):PaperAccess(files['database'],files['key_file'],ORIGIN)
 files['key_file'].chmod(0o600);link=tmp_path/'security'/'link.key';link.symlink_to(files['key_file'])
 with pytest.raises(RuntimeError):PaperAccess(files['database'],link,ORIGIN)

def test_restart_persists_owner_and_otp_floor_but_revokes_all_sessions(kernel,tmp_path):
 clock=Clock();files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET)
 def app():return create_paper_app(kernel,workspace_path=tmp_path/'workspace.sqlite3',access=PaperAccess(files['database'],files['key_file'],ORIGIN,clock=clock))
 with TestClient(app(),base_url=ORIGIN) as c:
  c.clock=clock;login(c);token=c.cookies.get('__Host-tickframe-paper')
 with TestClient(app(),base_url=ORIGIN) as c:
  c.clock=clock;assert c.get('/api/paper/config',headers={'Cookie':'__Host-tickframe-paper='+token}).status_code==401
  challenge=password_step(c).json()['challenge'];assert c.post('/api/paper/access/verify',json={'challenge':challenge,'code':otp(c)},headers=HEAD).status_code==401
  clock.advance(30);assert c.post('/api/paper/access/verify',json={'challenge':challenge,'code':otp(c)},headers=HEAD).status_code==200

def test_non_ascii_csrf_rejected_cleanly(secured):
 c=secured;login(c)
 r=c.post('/api/paper/workspaces',json={'request_id':uuid4().hex},headers=[(b'origin',ORIGIN.encode()),(b'x-paper-csrf',b'\xff'*64)])
 assert r.status_code==403

def test_credential_tamper_and_corrupt_store_fail_closed(tmp_path):
 files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET)
 with sqlite3.connect(files['database']) as db:db.execute("UPDATE owner SET otp_cipher=?",(b'x'*64,))
 from cryptography.exceptions import InvalidTag
 with pytest.raises(InvalidTag):PaperAccess(files['database'],files['key_file'],ORIGIN,clock=Clock())
 files['database'].write_bytes(b'not a sqlite database')
 with pytest.raises(sqlite3.DatabaseError):PaperAccess(files['database'],files['key_file'],ORIGIN,clock=Clock())

@pytest.mark.parametrize('peer',['127.0.0.1','203.0.113.9'])
def test_explicit_http_loopback_profile_not_remote_or_proxy_header_bypass(kernel,tmp_path,peer):
 origin='http://127.0.0.1:5188';files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET)
 access=PaperAccess(files['database'],files['key_file'],origin,clock=Clock())
 with TestClient(create_paper_app(kernel,workspace_path=tmp_path/'work.sqlite3',access=access),base_url=origin,client=(peer,1234)) as c:
  r=c.get('/api/paper/access/status',headers={'X-Forwarded-For':'127.0.0.1','X-Forwarded-Proto':'https'})
  assert r.status_code==(200 if peer=='127.0.0.1' else 403)
  if peer=='127.0.0.1':
   challenge=c.post('/api/paper/access/login',json={'username':USER,'password':PASSWORD},headers={'Origin':origin}).json()['challenge']
   result=c.post('/api/paper/access/verify',json={'challenge':challenge,'code':pyotp.TOTP(SECRET).at(1800000000)},headers={'Origin':origin})
   assert result.status_code==200 and 'Secure;' not in result.headers['set-cookie'] and 'HttpOnly' in result.headers['set-cookie']
   assert c.get('/api/paper/config').status_code==200

def test_no_secure_mode_without_durable_workspace(kernel,tmp_path):
 files=provision(tmp_path/'security',USER,PASSWORD,otp_secret=SECRET);access=PaperAccess(files['database'],files['key_file'],ORIGIN,clock=Clock())
 try:
  with pytest.raises(ValueError,match='durable workspaces'):create_paper_app(kernel,access=access)
 finally:access.close()
