"""Real fixed-kernel durable supplied-fiction workspace verification; no terminal."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.paper_system import create_paper_app

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel

ORIGIN = {'Origin': 'http://testserver'}


@pytest.fixture(scope='module')
def kernel(tmp_path_factory):
    return compile_kernel(tmp_path_factory.mktemp('workspace-kernel') / 'kernel')


@contextmanager
def service(kernel, path):
    with TestClient(create_paper_app(kernel, workspace_path=path, archive_path=path.with_name('archive.sqlite3'))) as client:
        yield client


@pytest.fixture
def client(kernel, tmp_path):
    with service(kernel, tmp_path / 'workspace.sqlite3') as client:
        client.workspace_path = tmp_path / 'workspace.sqlite3'
        yield client


def new(client, **kwargs):
    response = client.post('/api/paper/workspaces', json={'request_id': uuid4().hex, **kwargs}, headers=ORIGIN)
    assert response.status_code == 200, response.text
    return response.json()


def actions(*values):
    return [{'kind': k, 'value': v} for k, v in values]


RUN = actions(('select', 0), ('mode', 1), ('advance', 20))


def command(result, value=RUN, **kwargs):
    return {'request_id': uuid4().hex, 'expected_revision': result['workspace']['revision'], 'actions': value, **kwargs}


def apply(client, result, body=None):
    response = client.post('/api/paper/workspace/' + result['workspace']['id'] + '/commands', json=body or command(result), headers=ORIGIN)
    return response


def read(client, identity):
    return client.get('/api/paper/workspace/' + identity)


def test_persisted_flow_and_verified_journal(client):
    current = new(client)
    assert current['state']['requested_mode'] == 'Off' and current['workspace']['revision'] == 0
    updated = apply(client, current).json()
    assert updated['state']['positions'] and updated['workspace']['user_commands'] == 3
    assert read(client, current['workspace']['id']).json() == {k: v for k, v in updated.items() if k != 'receipt'}
    journal = client.get('/api/paper/workspace/' + current['workspace']['id'] + '/journal').json()
    assert len(journal['entries']) == 2 and journal['entries'][1]['prior'] == current['workspace']['digest']
    assert journal['workspace']['replay_verified']


def test_lost_reply_same_key_never_duplicates_exposure(client):
    first = new(client)
    body = command(first)
    committed = apply(client, first, body).json()
    duplicate = apply(client, first, body).json()
    assert duplicate['receipt']['duplicate'] and duplicate['workspace'] == committed['workspace']
    assert duplicate['state'] == committed['state']
    conflict = dict(body, actions=actions(('advance', 10)))
    assert apply(client, first, conflict).status_code == 409
    assert apply(client, first).status_code == 409


def test_creation_key_idempotent_and_not_reusable(client):
    key = uuid4().hex
    one = new(client, request_id=key)
    two = new(client, request_id=key)
    assert one['workspace'] == two['workspace'] and two['receipt']['duplicate']
    assert client.post('/api/paper/workspaces', json={'request_id': key, 'initial_cents': 200000}, headers=ORIGIN).status_code == 409
    assert len(client.get('/api/paper/workspaces').json()['workspaces']) == 1


def test_restart_retains_facts_and_revokes_paper(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    with service(kernel, path) as c:
        initial = new(c)
        body = command(initial)
        prior = apply(c, initial, body).json()
        identity = initial['workspace']['id']
    with service(kernel, path) as c:
        restored = read(c, identity).json()
        assert restored['state']['context'] == prior['state']['context'] + 1
        assert restored['state']['requested_mode'] == 'Off' and restored['state']['selected'] == -1
        for field in ('positions', 'trades', 'peak_cents', 'day_start_cents', 'intent_count', 'cash_cents', 'now_msc'):
            assert restored['state'][field] == prior['state'][field], field
        assert restored['workspace']['recoveries'] == 1
        # A pre-restart duplicate must return current Off, not its old successful Paper snapshot.
        duplicate = apply(c, initial, body).json()
        assert duplicate['receipt']['duplicate'] and duplicate['state']['requested_mode'] == 'Off'
        assert duplicate['workspace']['revision'] == restored['workspace']['revision']
        assert apply(c, initial).status_code == 409
        # New quote processing while Off still manages exposure after a cold recovery.
        managed = apply(c, restored, command(restored, actions(('advance', 60)))).json()
        assert managed['state']['accepted'] == prior['state']['accepted']
        assert len(managed['state']['trades']) > len(prior['state']['trades'])


def test_unresolved_faults_and_day_proof_survive_service_restart(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    with service(kernel, path) as c:
        initial = new(c)
        before = apply(c, initial, command(initial, actions(('unknown_next', 0)) + RUN + actions(('audit_fault', 0), ('storage_fault', 0), ('unverify_day', 0)))).json()
        assert before['state']['pending_id'] == 1
    with service(kernel, path) as c:
        after = read(c, initial['workspace']['id']).json()
        for field in ('pending_id', 'reserved_risk_cents', 'margin_cents', 'audit_fault', 'storage_fault', 'day_known', 'drawdown_latched', 'target_latched'):
            assert after['state'][field] == before['state'][field]
        assert after['state']['intents'][0]['state'] == 2
        assert after['state']['accepted'] == 0 and after['state']['positions'] == []


def test_concurrent_tabs_compare_and_swap_one_commit(client):
    initial = new(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: apply(client, initial), range(2)))
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert read(client, initial['workspace']['id']).json()['workspace']['revision'] == 1


def test_concurrent_duplicate_one_transition(client):
    initial = new(client)
    body = command(initial)
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: apply(client, initial, body), range(2)))
    assert [r.status_code for r in responses] == [200, 200]
    assert sorted(r.json()['receipt']['duplicate'] for r in responses) == [False, True]
    assert responses[0].json()['state'] == responses[1].json()['state']


@pytest.mark.parametrize('mutation', ['result', 'request', 'gap', 'head', 'delete_tail'])
def test_corrupt_journal_freezes_never_resets(client, mutation):
    initial = new(client)
    apply(client, initial)
    identity = initial['workspace']['id']
    with sqlite3.connect(client.workspace_path) as db:
        if mutation in ('result', 'request'):
            row = db.execute('SELECT entry FROM paper_workspace_journal WHERE id=? AND revision=1', (identity,)).fetchone()
            payload = json.loads(row[0])
            if mutation == 'result': payload['result']['state']['cash_cents'] += 1
            else: payload['request']['actions'][0]['value'] = 1
            db.execute('UPDATE paper_workspace_journal SET entry=? WHERE id=? AND revision=1', (json.dumps(payload), identity))
        elif mutation == 'gap':
            db.execute('DELETE FROM paper_workspace_journal WHERE id=? AND revision=0', (identity,))
        elif mutation == 'head':
            db.execute('UPDATE paper_workspace_heads SET digest=? WHERE id=?', ('f' * 64, identity))
        else:
            db.execute('DELETE FROM paper_workspace_journal WHERE id=? AND revision=1', (identity,))
    assert read(client, identity).status_code == 503
    assert apply(client, initial).status_code == 503
    with sqlite3.connect(client.workspace_path) as db:
        assert db.execute('SELECT revision FROM paper_workspace_heads WHERE id=?', (identity,)).fetchone()[0] == 1


def test_corrupt_or_foreign_database_not_reinitialized(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    path.write_bytes(b'not a sqlite database')
    with service(kernel, path) as c:
        assert c.get('/api/paper/workspaces').status_code == 503
        assert c.post('/api/paper/workspaces', json={'request_id': uuid4().hex}, headers=ORIGIN).status_code == 503
    assert path.read_bytes() == b'not a sqlite database'


def test_missing_schema_not_treated_as_empty(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    sqlite3.connect(path).close()
    with service(kernel, path) as c:
        assert c.get('/api/paper/workspaces').status_code == 503


def test_writer_exclusion(kernel, client):
    with pytest.raises(RuntimeError, match='already has a writer'):
        with service(kernel, client.workspace_path):
            pass
    assert new(client)['state']['requested_mode'] == 'Off'


def test_native_refusal_rolls_back_no_receipt(client):
    initial = new(client)
    assert apply(client, initial, command(initial, actions(('discard_unknown', 0)))).status_code == 409
    current = read(client, initial['workspace']['id']).json()
    assert current['workspace'] == initial['workspace']


def test_sql_failure_rolls_back_and_no_acknowledgement(client, monkeypatch):
    import app.paper_workspace as module
    initial = new(client)
    original = module.WorkspaceStore.append
    def fail(*args):
        original(*args)
        raise sqlite3.OperationalError('supplied save failure before commit')
    with monkeypatch.context() as patch:
        patch.setattr(module.WorkspaceStore, 'append', staticmethod(fail))
        assert apply(client, initial).status_code == 503
    assert read(client, initial['workspace']['id']).json()['workspace'] == initial['workspace']


def test_command_capacity_does_not_evict_and_recovery_has_own_budget(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    with service(kernel, path) as c:
        current = new(c)
        for _ in range(8):
            current = apply(c, current, command(current, actions(*[('mode', 0)] * 8))).json()
        assert current['workspace']['user_commands'] == 64
        assert apply(c, current).status_code == 409
    with service(kernel, path) as c:
        recovered = read(c, current['workspace']['id']).json()
        assert recovered['state']['requested_mode'] == 'Off' and recovered['workspace']['recoveries'] == 1
        assert len(recovered['experiment']['actions']) == 65
        saved = c.post('/api/paper/archive', json=recovered['experiment'], headers=ORIGIN)
        assert saved.status_code == 200
        assert c.get('/api/paper/archive/' + saved.json()['id']).json()['replay_verified']


def test_workspace_capacity_no_eviction(client):
    identities = [new(client)['workspace']['id'] for _ in range(16)]
    assert client.post('/api/paper/workspaces', json={'request_id': uuid4().hex}, headers=ORIGIN).status_code == 507
    assert {r['id'] for r in client.get('/api/paper/workspaces').json()['workspaces']} == set(identities)


@pytest.mark.parametrize('payload', [
    {'request_id': 'no'}, {'request_id': uuid4().hex, 'scenario': 'live'},
    {'request_id': uuid4().hex, 'seed': True}, {'request_id': uuid4().hex, 'initial_cents': 99},
    {'request_id': uuid4().hex, 'actions': RUN}, {'request_id': uuid4().hex, 'risk': 99}
])
def test_creation_schema(client, payload):
    assert client.post('/api/paper/workspaces', json=payload, headers=ORIGIN).status_code == 422


@pytest.mark.parametrize('extra', [
    {'expected_revision': True}, {'expected_revision': -1}, {'expected_revision': 129},
    {'request_id': 'x'}, {'actions': []}, {'actions': [{'kind': 'mode', 'value': 2}]},
    {'actions': [{'kind': 'mode', 'value': 0}] * 9}, {'account': 'real'}
])
def test_command_schema(client, extra):
    initial = new(client)
    assert apply(client, initial, command(initial, **extra)).status_code == 422


def test_invalid_identity_and_origin(client):
    assert read(client, '../wrong').status_code == 404
    assert read(client, 'f' * 32).status_code == 404
    assert client.post('/api/paper/workspaces', json={'request_id': uuid4().hex}, headers={'Origin': 'https://evil.example'}).status_code == 403


def test_workspace_opt_in(kernel):
    with TestClient(create_paper_app(kernel)) as c:
        assert c.get('/api/paper/config').json()['workspace_available'] is False
        assert c.get('/api/paper/workspaces').status_code == 404


@pytest.mark.parametrize('window', ['before_commit', 'after_commit'])
def test_real_process_death_and_lost_reply(kernel, tmp_path, window):
    path = tmp_path / 'workspace.sqlite3'
    with service(kernel, path) as c:
        initial = new(c)
    body = command(initial)
    program = '''
import json,os,sys
from pathlib import Path
from app.paper_system import NativePaper
from app.paper_workspace import WorkspaceStore,WorkspaceCommand
store=WorkspaceStore(Path(sys.argv[1]),NativePaper(Path(sys.argv[2])))
current=store.get(sys.argv[3]);body=json.loads(sys.argv[4]);body['expected_revision']=current['workspace']['revision']
if sys.argv[5]=='before_commit':
 original=store.append
 def stop(*args):
  original(*args);os._exit(73)
 store.append=stop
store.apply(sys.argv[3],WorkspaceCommand.model_validate(body))
os._exit(74)
'''
    identity = initial['workspace']['id']
    completed = subprocess.run([sys.executable, '-c', program, str(path), str(kernel), identity, json.dumps(body), window],
                               cwd=ROOT / 'Backend', timeout=15, capture_output=True, text=True)
    assert completed.returncode == (73 if window == 'before_commit' else 74), completed.stderr
    with service(kernel, path) as c:
        current = read(c, identity).json()
        assert current['state']['requested_mode'] == 'Off' and current['state']['selected'] == -1
        if window == 'before_commit':
            assert current['state']['accepted'] == 0 and current['state']['positions'] == []
        else:
            assert current['state']['accepted'] > 0 and current['state']['positions']
            # The child started after a recovery, so its original expected revision was one.
            body['expected_revision'] = 1
            duplicate = apply(c, initial, body).json()
            assert duplicate['receipt']['duplicate'] and duplicate['state']['requested_mode'] == 'Off'
            assert duplicate['state']['accepted'] == current['state']['accepted']


def test_drawdown_latch_survives_cold_recovery(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    with service(kernel, path) as c:
        initial = new(c, scenario='shock')
        prior = apply(c, initial, command(initial, actions(('select', 0), ('mode', 1), ('advance', 60)))).json()
        assert prior['state']['drawdown_latched']
    with service(kernel, path) as c:
        current = read(c, initial['workspace']['id']).json()
        assert current['state']['drawdown_latched']
        assert current['state']['peak_cents'] == prior['state']['peak_cents']
        assert current['state']['requested_mode'] == 'Off'


def test_source_change_freezes_workspace_without_rewrite(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    with service(kernel, path) as c:
        initial = new(c)
        apply(c, initial)
    from app.paper_system import NativePaper
    from app.paper_workspace import WorkspaceStore
    changed = NativePaper(kernel)
    changed.digest = 'f' * 64
    store = WorkspaceStore(path, changed)
    try:
        with pytest.raises(Exception, match='frozen'):
            store.get(initial['workspace']['id'])
        with sqlite3.connect(path) as db:
            assert db.execute('SELECT count(*) FROM paper_workspace_journal').fetchone()[0] == 2
    finally:
        store.close()


def test_recovery_budget_freezes_instead_of_reset(kernel, tmp_path):
    path = tmp_path / 'workspace.sqlite3'
    with service(kernel, path) as c:
        initial = new(c)
    for count in range(1, 65):
        with service(kernel, path) as c:
            current = read(c, initial['workspace']['id']).json()
            assert current['workspace']['recoveries'] == count
            assert current['state']['requested_mode'] == 'Off'
    with service(kernel, path) as c:
        assert read(c, initial['workspace']['id']).status_code == 503
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT count(*) FROM paper_workspace_journal').fetchone()[0] == 65


def test_cold_bad_head_is_not_recovered_or_rewritten(kernel, tmp_path):
    path = tmp_path/'workspace.sqlite3'
    with service(kernel, path) as c:
        initial = new(c)
    with sqlite3.connect(path) as db:
        db.execute('UPDATE paper_workspace_heads SET digest=?', ('f'*64,))
    before = path.read_bytes()
    with service(kernel, path) as c:
        assert read(c, initial['workspace']['id']).status_code == 503
        with sqlite3.connect(path) as db:
            assert db.execute('SELECT count(*) FROM paper_workspace_journal').fetchone()[0] == 1
            assert db.execute('SELECT revision FROM paper_workspace_heads').fetchone()[0] == 0
    assert path.read_bytes() == before
