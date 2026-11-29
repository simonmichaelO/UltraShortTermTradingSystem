"""Single-origin and archive integration tests for the new standalone application."""

from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.offline_replay import PREFIX, arena_preview, create_replay_app
from app.replay.model import ReplayInput

INPUT = ReplayInput().model_dump()
HOST = '127.0.0.1:5184'
BASE_URL = f'http://{HOST}'
ORIGIN = {'Origin': BASE_URL, 'Sec-Fetch-Site': 'same-origin'}


@pytest.fixture
def anyio_backend():
    return 'asyncio'


@pytest.fixture
def archive_path(tmp_path):
    return tmp_path / 'disposable' / 'test.sqlite3'


@pytest.fixture
def dist(tmp_path):
    path = tmp_path / 'dist'
    assets = path / 'assets'
    assets.mkdir(parents=True)
    (path / 'index.html').write_text('<!doctype html><title>Offline Replay</title>', encoding='utf-8')
    (assets / 'index-safe.js').write_text('const generated = true;', encoding='utf-8')
    (assets / 'test.sqlite3').write_bytes(b'private')
    return path


def client(dist, archive_path, *, host=HOST, peer='127.0.0.1', headers=None):
    app = create_replay_app(dist, archive_path=archive_path)
    transport = ASGITransport(app=app, client=(peer, 42001))
    return AsyncClient(transport=transport, base_url=f'http://{host}', headers=headers)


@pytest.mark.anyio
async def test_loopback_runs_only_create_data_on_explicit_save(dist, archive_path):
    async with client(dist, archive_path) as browser:
        shell = await browser.get('/')
        assert shell.status_code == 200 and "frame-ancestors 'none'" in shell.headers['content-security-policy']
        assert (await browser.get('/assets/index-safe.js')).status_code == 200
        cfg = await browser.get(f'{PREFIX}/config')
        assert cfg.json()['mode'] == 'loopback' and cfg.json()['can_save_runs']
        assert cfg.json()['mt5_connection'] == 'not_configured' and cfg.json()['real_controls_available'] is False
        assert cfg.headers['cache-control'] == 'no-store' and cfg.headers['x-content-type-options'] == 'nosniff'
        r = await browser.get(f'{PREFIX}/result', params=INPUT)
        assert r.status_code == 200 and r.json()['summary']['net_cents'] == 11_658
        listing = await browser.get(f'{PREFIX}/runs')
        assert listing.json() == {'schema_version': 1, 'data_source': 'synthetic_replay', 'storage': 'not_created', 'runs': []}
        assert (await browser.get(f'{PREFIX}/runs/' + 'a' * 64)).status_code == 404
        assert not archive_path.parent.exists()
        saved = await browser.post(f'{PREFIX}/runs', headers=ORIGIN, json=INPUT)
        assert saved.status_code == 201 and saved.json()['created'] is True
        info = saved.json()['run']
        data = (await browser.get(f'{PREFIX}/runs/{info["run_id"]}')).json()
        assert data['result'] == r.json() and data['run'] == info
        original = archive_path.read_bytes()
        duplicate = await browser.post(f'{PREFIX}/runs', headers=ORIGIN, json=INPUT)
        assert duplicate.status_code == 200 and duplicate.json()['created'] is False
        assert duplicate.json()['run'] == info
        listing = (await browser.get(f'{PREFIX}/runs')).json()
        assert listing['storage'] == 'sqlite' and listing['runs'] == [info]
        assert archive_path.read_bytes() == original


@pytest.mark.anyio
@pytest.mark.parametrize('host,peer,headers', [
    ('ticks.example', '127.0.0.1', {}), ('localhost.bad.example', '127.0.0.1', {}),
    (HOST, '192.0.2.2', {}), (HOST, '127.0.0.1', {'Forwarded': 'for=192.0.2.2'}),
    (HOST, '127.0.0.1', {'X-Forwarded-Host': 'localhost'}), (HOST, '127.0.0.1', {'X-Real-IP': '127.0.0.1'}),
])
async def test_nonlocal_peer_host_or_forwarded_request_is_blocked(dist, archive_path, host, peer, headers):
    async with client(dist, archive_path, host=host, peer=peer, headers=headers) as browser:
        assert (await browser.get('/')).status_code == 403
        assert (await browser.get(f'{PREFIX}/config')).status_code == 403
        assert (await browser.post(f'{PREFIX}/runs', json=INPUT, headers=ORIGIN)).json() == {'error': 'loopback_only'}
    assert not archive_path.exists()


@pytest.mark.anyio
async def test_refused_write_requests_never_create_a_database(dist, archive_path):
    async with client(dist, archive_path) as browser:
        path = f'{PREFIX}/runs'
        for headers in ({}, {'Origin': 'https://outside.invalid'}, {'Origin': 'null'},
                        {'Origin': 'https://' + HOST}, {**ORIGIN, 'Sec-Fetch-Site': 'cross-site'}):
            rejected = await browser.post(path, headers=headers, json=INPUT)
            assert rejected.status_code == 403 and rejected.json()['error'] == 'same_origin_required'
            assert 'access-control-allow-origin' not in rejected.headers
        assert (await browser.post(path, headers=ORIGIN, data=INPUT)).status_code == 415
        for invalid in ({}, {**INPUT, 'seed': '42'}, {**INPUT, 'seed': True}, {**INPUT, 'starting_equity_cents': 999},
                        {**INPUT, 'leverage': 1000}, {**INPUT, 'quotes': []}, {**INPUT, 'instrument': 'EURUSDm'}, []):
            assert (await browser.post(path, headers=ORIGIN, json=invalid)).status_code == 422
        ct = {**ORIGIN, 'Content-Type': 'application/json'}
        assert (await browser.post(path, headers=ct, content=b' ' * 1025)).status_code == 413
        assert (await browser.post(path, headers=ct, content=b'{"seed":1,"seed":2}')).status_code == 422
        for method in ('OPTIONS', 'DELETE', 'PUT', 'PATCH'):
            assert (await browser.request(method, path)).status_code == 405
    assert not archive_path.parent.exists()


@pytest.mark.anyio
@pytest.mark.parametrize('query', ['seed=-1', 'seed=3&seed=4', 'seed=1.5', 'seed=2147483648', 'instrument=EURUSDm',
                                  'starting_equity_cents=999', 'scenario=live', 'raw=1', 'seed=' + '1' * 175])
async def test_result_route_rejects_unknown_repeated_or_invalid_args(dist, archive_path, query):
    async with client(dist, archive_path) as browser:
        assert (await browser.get(f'{PREFIX}/result?{query}')).json() == {'error': 'invalid_replay_inputs'}
    assert not archive_path.exists()


@pytest.mark.anyio
async def test_corrupt_archive_is_unavailable_but_replay_still_works(dist, archive_path):
    archive_path.parent.mkdir()
    archive_path.write_bytes(b'not SQLite')
    async with client(dist, archive_path) as browser:
        for method, path, kwargs in [('GET', f'{PREFIX}/runs', {}), ('GET', f'{PREFIX}/runs/' + 'b' * 64, {}),
                                     ('POST', f'{PREFIX}/runs', {'headers': ORIGIN, 'json': INPUT})]:
            r = await browser.request(method, path, **kwargs)
            assert (r.status_code, r.json()) == (503, {'error': 'archive_unavailable'})
        assert (await browser.get(f'{PREFIX}/result')).status_code == 200
    assert archive_path.read_bytes() == b'not SQLite'


@pytest.mark.anyio
async def test_no_fs_src_auth_or_order_routes(dist, archive_path):
    async with client(dist, archive_path) as browser:
        for path in ('/assets/test.sqlite3', '/assets/index.js.map', '/assets/%2e%2e/index.html', '/src/main.jsx',
                     '/LocalData/OfflineReplay/replay-runs.sqlite3', '/api/v1/orders', '/api/v1/auth/session',
                     '/api/v1/sample-history', '/openapi.json', '/docs'):
            assert (await browser.get(path)).status_code == 404
        assert (await browser.post(f'{PREFIX}/result', json=INPUT)).status_code == 405


@pytest.mark.anyio
async def test_arena_factory_has_no_archive_even_if_env_points_to_one(monkeypatch, archive_path):
    monkeypatch.setenv('TICKFRAME_REPLAY_DB', str(archive_path))
    app = arena_preview()
    async with AsyncClient(transport=ASGITransport(app=app, client=('192.0.2.2', 42001)),
                           base_url='https://5184-arena.example', headers={'X-Forwarded-Proto': 'https'}) as browser:
        r = await browser.get(f'{PREFIX}/config')
        assert r.status_code == 200 and 'frame-ancestors' not in r.headers['content-security-policy']
        assert r.json()['mode'] == 'arena_preview' and r.json()['can_save_runs'] is False
        assert (await browser.get(f'{PREFIX}/result')).json()['summary']['closed_trades'] == 10
        assert (await browser.get(f'{PREFIX}/runs')).status_code == 404
        assert (await browser.post(f'{PREFIX}/runs', json=INPUT)).status_code == 404
        assert (await browser.get(f'{PREFIX}/runs/' + 'a' * 64)).status_code == 404
    assert not archive_path.parent.exists()


@contextmanager
def _start_real_server(archive: Path, log_path: Path):
    with log_path.open('wb') as log:
        cmd = [sys.executable, '-m', 'uvicorn', 'app.offline_replay:from_environment', '--factory',
               '--host', '127.0.0.1', '--port', '0', '--no-proxy-headers', '--no-access-log']
        env = {**os.environ, 'TICKFRAME_REPLAY_DB': str(archive)}
        with subprocess.Popen(cmd, cwd=Path(__file__).resolve().parents[1], env=env, stdout=log, stderr=log) as process:
            try:
                until = time.monotonic() + 12
                while process.poll() is None and time.monotonic() < until:
                    match = re.search(r'Uvicorn running on (http://127\.0\.0\.1:\d+)', log_path.read_text(encoding='utf-8'))
                    if match:
                        with httpx.Client(base_url=match[1], timeout=3, trust_env=False) as client:
                            yield process.pid, client
                            return
                    time.sleep(0.035)
                raise AssertionError(f'Uvicorn did not start: {log_path.read_text(encoding="utf-8")}')
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(3)


def test_full_http_restart_and_closed_file_backup_restore_preserve_two_runs(tmp_path, archive_path):
    bodies = []
    with _start_real_server(archive_path, tmp_path / 'first.log') as (first_pid, web):
        assert web.get(f'{PREFIX}/config').json()['can_save_runs']
        assert web.get(f'{PREFIX}/runs').json()['runs'] == []
        assert not archive_path.exists()
        for params in (INPUT, {**INPUT, 'scenario': 'feed_gap', 'seed': 25}):
            synthetic = web.get(f'{PREFIX}/result', params=params).json()
            response = web.post(f'{PREFIX}/runs', headers={'Origin': str(web.base_url).rstrip('/')}, json=params)
            assert response.status_code == 201
            bodies.append((response.json()['run'], synthetic))
    original = sha256(archive_path.read_bytes()).hexdigest()
    with _start_real_server(archive_path, tmp_path / 'restart.log') as (second_pid, web):
        assert first_pid != second_pid
        assert web.get(f'{PREFIX}/runs').json()['runs'] == [body[0] for body in reversed(bodies)]
        for item, run in bodies:
            detail = web.get(f'{PREFIX}/runs/{item["run_id"]}').json()
            assert detail['run'] == item and detail['result'] == run
        assert not list(archive_path.parent.glob('test.sqlite3-*'))
    backup = tmp_path / 'separate copy.sqlite3'
    shutil.copyfile(archive_path, backup)
    with _start_real_server(backup, tmp_path / 'restore.log') as (_, web):
        assert web.get(f'{PREFIX}/runs').json()['runs'] == [body[0] for body in reversed(bodies)]
        for item, run in bodies:
            assert web.get(f'{PREFIX}/runs/{item["run_id"]}').json()['result'] == run
    assert sha256(archive_path.read_bytes()).hexdigest() == sha256(backup.read_bytes()).hexdigest() == original
