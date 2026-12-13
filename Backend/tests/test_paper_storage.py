"""Actual API/native-source continuity failures. Disposable local files only."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import os
import shutil
import sqlite3
import subprocess
import sys
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from app.paper_system import create_paper_app, Archive, NativePaper
from app.paper_workspace import WorkspaceStore

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel
ORIGIN = {'Origin': 'http://testserver'}


@pytest.fixture(scope='module')
def kernel(tmp_path_factory):
    return compile_kernel(tmp_path_factory.mktemp('storage-kernel') / 'kernel')


@contextmanager
def service(kernel, root):
    with TestClient(create_paper_app(kernel, workspace_path=root/'workspace.sqlite3', archive_path=root/'archive.sqlite3')) as client:
        yield client


@pytest.fixture
def client(kernel, tmp_path):
    with service(kernel, tmp_path) as client:
        client.root = tmp_path
        yield client


def populate(client, kind):
    if kind == 'workspace':
        response = client.post('/api/paper/workspaces', json={'request_id': uuid4().hex}, headers=ORIGIN)
        assert response.status_code == 200, response.text
        return response.json()['workspace']['id']
    response = client.post('/api/paper/archive', json={}, headers=ORIGIN)
    assert response.status_code == 200, response.text
    return response.json()['id']


def endpoints(kind, identity):
    return ['/api/paper/workspaces', f'/api/paper/workspace/{identity}', f'/api/paper/workspace/{identity}/journal'] if kind == 'workspace' else ['/api/paper/archive', f'/api/paper/archive/{identity}']


def write(client, kind, identity=None):
    if kind == 'workspace' and identity:
        return client.post(f'/api/paper/workspace/{identity}/commands', json={'request_id':uuid4().hex,'expected_revision':0,'actions':[{'kind':'mode','value':1}]}, headers=ORIGIN)
    return client.post('/api/paper/workspaces' if kind == 'workspace' else '/api/paper/archive', json={'request_id':uuid4().hex} if kind == 'workspace' else {}, headers=ORIGIN)


def assert_frozen(client, kind, identity):
    for endpoint in endpoints(kind, identity):
        response = client.get(endpoint)
        assert response.status_code == 503, response.text
        assert response.json()['storage_fault'] == kind
    assert write(client, kind, identity).status_code == 503
    assert write(client, kind).status_code == 503
    health = client.get('/api/paper/storage')
    assert health.status_code == 200
    assert health.json()[kind]['status'] == 'frozen'
    assert str(client.root) not in health.text  # No filesystem paths or stored payloads.


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_unlinked_database_not_recreated_and_restore_does_not_clear_live_fault(client, kind):
    identity = populate(client, kind)
    path = client.root / f'{kind}.sqlite3'
    held = path.with_suffix('.held')
    path.rename(held)
    assert_frozen(client, kind, identity)
    assert not path.exists()
    held.rename(path)
    assert_frozen(client, kind, identity)
    # Other store stays independently available; no global reset/flatten implied.
    other = 'archive' if kind == 'workspace' else 'workspace'
    assert client.get('/api/paper/storage').json()[other]['status'] == 'verified'


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_identical_replacement_is_not_accepted(client, kind):
    identity = populate(client, kind)
    path = client.root / f'{kind}.sqlite3'
    before = path.read_bytes()
    replacement = path.with_suffix('.replacement')
    replacement.write_bytes(before)
    os.replace(replacement, path)
    assert_frozen(client, kind, identity)
    assert path.read_bytes() == before


@pytest.mark.parametrize('kind', ['workspace','archive'])
@pytest.mark.parametrize('damage', ['unlink','replace'])
def test_writer_witness_disappearance_or_replacement(client, kind, damage):
    identity = populate(client, kind)
    lock = client.root / f'{kind}.sqlite3.writer.lock'
    lock.unlink()
    if damage == 'replace':
        lock.write_bytes(b'')
    assert_frozen(client, kind, identity)


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_missing_database_beside_witness_refused_after_restart(kernel, tmp_path, kind):
    with service(kernel, tmp_path) as client:
        populate(client, kind)
    path = tmp_path/f'{kind}.sqlite3'
    path.rename(path.with_suffix('.retained'))
    with pytest.raises(RuntimeError, match='missing.*witness'):
        with service(kernel, tmp_path):
            pass
    assert not path.exists()


@pytest.mark.parametrize('kind', ['workspace','archive'])
@pytest.mark.parametrize('damage', ['symlink','hardlink','fifo'])
def test_database_alias_or_special_file_refused(kernel, tmp_path, kind, damage):
    path = tmp_path/f'{kind}.sqlite3'
    target = tmp_path/'retained-original'
    target.write_bytes(b'not a database; preserve this')
    if damage == 'symlink':
        path.symlink_to(target)
    elif damage == 'hardlink':
        os.link(target, path)
    else:
        os.mkfifo(path)
    before = target.read_bytes()
    with pytest.raises(RuntimeError, match='regular file'):
        with service(kernel, tmp_path):
            pass
    assert target.read_bytes() == before


@pytest.mark.parametrize('kind', ['workspace','archive'])
@pytest.mark.parametrize('suffix', ['-journal','-wal','-shm'])
def test_aliased_sqlite_sidecar_is_refused_before_open(client, kind, suffix):
    identity = populate(client, kind)
    target = client.root/'do-not-write'
    target.write_bytes(b'original')
    sidecar = client.root/f'{kind}.sqlite3{suffix}'
    sidecar.symlink_to(target)
    assert_frozen(client, kind, identity)
    assert target.read_bytes() == b'original'


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_symlink_ancestor_not_resolved_away(kernel, tmp_path, kind):
    real = tmp_path/'real'; real.mkdir()
    alias = tmp_path/'alias'; alias.symlink_to(real, target_is_directory=True)
    cls = WorkspaceStore if kind == 'workspace' else Archive
    with pytest.raises(RuntimeError, match='ancestor'):
        cls(alias/'store.sqlite3', NativePaper(kernel)) if kind == 'workspace' else cls(alias/'store.sqlite3')
    assert list(real.iterdir()) == []


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_same_inode_cold_snapshot_rollback_detected_in_running_service(client, kind):
    identity = populate(client, kind)
    path = client.root/f'{kind}.sqlite3'
    snapshot = client.root/'snapshot.sqlite3'
    with sqlite3.connect(path) as db, sqlite3.connect(snapshot) as saved:
        db.backup(saved)
    if kind == 'workspace':
        assert write(client, kind, identity).status_code == 200
    else:
        populate(client, kind)
    inode = path.stat().st_ino
    with sqlite3.connect(snapshot) as saved, sqlite3.connect(path) as db:
        saved.backup(db)
    assert path.stat().st_ino == inode
    before = path.read_bytes()
    assert_frozen(client, kind, identity)
    assert path.read_bytes() == before


@pytest.mark.parametrize('kind', ['workspace','archive'])
@pytest.mark.parametrize('damage', ['version','trigger','table','index','delete'])
def test_schema_and_registry_change_fail_closed_without_repair(client, kind, damage):
    identity = populate(client, kind)
    path = client.root/f'{kind}.sqlite3'
    table = 'paper_workspace_heads' if kind == 'workspace' else 'paper_runs'
    with sqlite3.connect(path) as db:
        if damage == 'version': db.execute('PRAGMA user_version=99')
        elif damage == 'trigger': db.execute(f'CREATE TRIGGER extra AFTER INSERT ON {table} BEGIN SELECT 1; END')
        elif damage == 'table': db.execute('CREATE TABLE unexpected (id INTEGER)')
        elif damage == 'index': db.execute(f'CREATE INDEX extra ON {table}(id)')
        else: db.execute(f'DELETE FROM {table} WHERE id=?', (identity,))
    before = path.read_bytes()
    assert_frozen(client, kind, identity)
    assert path.read_bytes() == before


def test_archive_single_writer_in_another_process(kernel, client):
    identity = populate(client, 'archive')
    program = "from pathlib import Path;from app.paper_system import Archive;Archive(Path(__import__('sys').argv[1]))"
    run = subprocess.run([sys.executable,'-c',program,str(client.root/'archive.sqlite3')],cwd=ROOT/'Backend',capture_output=True,text=True,timeout=10)
    assert run.returncode != 0 and 'already has a writer' in run.stderr
    assert client.get('/api/paper/archive/'+identity).status_code == 200


def test_health_is_read_only_and_not_a_replay_or_mode_command(client):
    identity = populate(client, 'workspace')
    assert write(client, 'workspace', identity).status_code == 200
    before = client.get('/api/paper/workspace/'+identity).json()
    for _ in range(3):
        health = client.get('/api/paper/storage').json()
        assert health['workspace'] == {'status':'verified','records':1,'frozen_datasets':0}
        assert health['order_capability'] is False
    after = client.get('/api/paper/workspace/'+identity).json()
    assert after == before
    assert after['state']['requested_mode'] == 'Paper'


def test_existing_schema_and_rows_unchanged_by_archive_reopen(kernel, tmp_path):
    with service(kernel, tmp_path) as client:
        identity = populate(client, 'archive')
    path = tmp_path/'archive.sqlite3'
    before = sha256(path.read_bytes()).hexdigest()
    with service(kernel, tmp_path) as client:
        assert client.get('/api/paper/archive/'+identity).json()['replay_verified']
    assert sha256(path.read_bytes()).hexdigest() == before


def test_no_store_profile_reports_disabled(kernel):
    with TestClient(create_paper_app(kernel)) as client:
        health = client.get('/api/paper/storage').json()
        assert health['workspace'] == health['archive'] == {'status':'disabled'}


def test_mid_command_file_loss_rolls_back_no_success_receipt(client, monkeypatch):
    identity = populate(client, 'workspace')
    original = WorkspaceStore.append
    held = client.root/'retained.sqlite3'
    def lose(*args):
        result = original(*args)
        (client.root/'workspace.sqlite3').rename(held)
        return result
    with monkeypatch.context() as patch:
        patch.setattr(WorkspaceStore, 'append', staticmethod(lose))
        response = write(client, 'workspace', identity)
        assert response.status_code == 503 and response.json()['storage_fault'] == 'workspace'
    assert not (client.root/'workspace.sqlite3').exists()
    with sqlite3.connect(held) as db:
        assert db.execute('SELECT revision FROM paper_workspace_heads').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM paper_workspace_journal').fetchone()[0] == 1


@pytest.mark.parametrize('kind', ['workspace','archive'])
@pytest.mark.parametrize('window', ['before_commit','after_commit'])
def test_uncertain_commit_freezes_until_explicit_service_recovery(kernel, client, monkeypatch, kind, window):
    identity = populate(client, kind)
    store = client.app.state.paper_workspace if kind == 'workspace' else None
    # Archive lifetime is deliberately private; probe the shared lease through the
    # bound archive route closure without adding any production fault endpoint.
    if store is None:
        endpoint = next(r.endpoint for r in client.app.routes if getattr(r,'path','') == '/api/paper/archive' and 'GET' in r.methods)
        store = dict(zip(endpoint.__code__.co_freevars, (cell.cell_contents for cell in endpoint.__closure__)))['archive']
    original = store.file.open
    class Ambiguous:
        def __init__(self, db): self.db = db
        def __getattr__(self, key): return getattr(self.db, key)
        def commit(self):
            if window == 'after_commit': self.db.commit()
            raise sqlite3.OperationalError('supplied ambiguous commit')
    with monkeypatch.context() as patch:
        patch.setattr(store.file, 'open', lambda: Ambiguous(original()))
        assert write(client, kind, identity).status_code == 503
    assert_frozen(client, kind, identity)
    path = client.root/f'{kind}.sqlite3'
    with sqlite3.connect(path) as db:
        if kind == 'workspace':
            assert db.execute('SELECT revision FROM paper_workspace_heads').fetchone()[0] == (1 if window == 'after_commit' else 0)
        else:
            assert db.execute('SELECT count(*) FROM paper_runs').fetchone()[0] == (2 if window == 'after_commit' else 1)


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_in_place_truncation_is_not_empty_store(client, kind):
    identity = populate(client, kind)
    path = client.root/f'{kind}.sqlite3'
    path.write_bytes(b'')
    assert_frozen(client, kind, identity)
    assert path.read_bytes() == b''


def test_archive_bad_inputs_never_return_500_or_get_repaired(kernel, tmp_path):
    with service(kernel, tmp_path) as client:
        populate(client, 'archive')
    path = tmp_path/'archive.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('UPDATE paper_runs SET inputs=?', ('{"actions":[],"actions":[]}',))
    before = path.read_bytes()
    with pytest.raises(HTTPException, match='schema/inventory'):
        create_paper_app(kernel, archive_path=path)
    assert path.read_bytes() == before


def test_runtime_rw_open_itself_cannot_create_file(tmp_path, monkeypatch):
    archive = Archive(tmp_path/'archive.sqlite3')
    path = archive.path
    try:
        path.rename(path.with_suffix('.held'))
        # Isolate the second layer: even if a preceding identity check were
        # bypassed/raced, SQLite's runtime open must not create the absent file.
        monkeypatch.setattr(archive.file, 'check', lambda: None)
        with pytest.raises(sqlite3.OperationalError):
            archive.file.open()
        assert not path.exists()
    finally:
        archive.close()


def test_archive_connections_are_closed_not_accumulated(tmp_path):
    archive = Archive(tmp_path/'archive.sqlite3')
    try:
        before = len(list(Path('/proc/self/fd').iterdir()))
        for _ in range(100): assert archive.list() == []
        assert len(list(Path('/proc/self/fd').iterdir())) == before
    finally:
        archive.close()


@pytest.mark.parametrize('window', ['before_commit','after_commit'])
def test_archive_real_process_death_and_cold_reopen(kernel, tmp_path, window):
    path = tmp_path/'archive.sqlite3'
    archive = Archive(path)
    archive.close()
    program = '''
import os,sys
from pathlib import Path
from app.paper_system import Archive,NativePaper,Experiment
archive=Archive(Path(sys.argv[1]));result=NativePaper(Path(sys.argv[2])).evaluate(Experiment())
original=archive.file.open
class Stop:
 def __init__(self,db):self.db=db
 def __getattr__(self,k):return getattr(self.db,k)
 def commit(self):
  if sys.argv[3]=='after_commit':self.db.commit();os._exit(84)
  os._exit(83)
archive.file.open=lambda:Stop(original())
archive.save(result)
'''
    run = subprocess.run([sys.executable,'-c',program,str(path),str(kernel),window],cwd=ROOT/'Backend',capture_output=True,text=True,timeout=15)
    assert run.returncode == (84 if window == 'after_commit' else 83), run.stderr
    archive = Archive(path)
    try:
        rows = archive.list()
        assert len(rows) == (1 if window == 'after_commit' else 0)
        if rows: assert archive.read(rows[0]['id'], NativePaper(kernel))['replay_verified']
    finally:
        archive.close()


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_bad_sqlite_header_latches_even_if_old_bytes_put_back(client, kind):
    identity = populate(client, kind)
    path = client.root/f'{kind}.sqlite3'
    original = path.read_bytes()
    path.write_bytes(b'not a SQLite database')
    assert_frozen(client, kind, identity)
    path.write_bytes(original)
    assert_frozen(client, kind, identity)


@pytest.mark.parametrize('kind', ['workspace','archive'])
def test_missing_nested_directory_under_symlink_not_created(kernel, tmp_path, kind):
    real = tmp_path/'real';real.mkdir()
    alias = tmp_path/'alias';alias.symlink_to(real,target_is_directory=True)
    path = alias/'do-not-create'/'db.sqlite3'
    with pytest.raises(RuntimeError, match='ancestor'):
        WorkspaceStore(path,NativePaper(kernel)) if kind == 'workspace' else Archive(path)
    assert list(real.iterdir()) == []


@pytest.mark.parametrize('kind', ['workspace','archive'])
@pytest.mark.parametrize('damage', ['symlink','hardlink','fifo'])
def test_invalid_writer_witness_refused_without_touching_target(kernel, tmp_path, kind, damage):
    path = tmp_path/f'{kind}.sqlite3'
    lock = Path(str(path)+'.writer.lock')
    target = tmp_path/'held';target.write_bytes(b'held witness')
    if damage == 'symlink': lock.symlink_to(target)
    elif damage == 'hardlink': os.link(target,lock)
    else: os.mkfifo(lock)
    with pytest.raises(RuntimeError):
        WorkspaceStore(path,NativePaper(kernel)) if kind == 'workspace' else Archive(path)
    assert target.read_bytes() == b'held witness'
    assert not path.exists()
