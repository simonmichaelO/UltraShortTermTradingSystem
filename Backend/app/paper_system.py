"""Integrated native-source Paper workbench. No MT5, broker, credentials or live controls.

The API passes bounded integer commands to one fixed portable kernel executable;
it does not implement the strategy/risk/position engine in Python. Its anonymous
archive accepts synthetic experiments only and is NOT production authentication.
"""
from __future__ import annotations

import argparse
from contextlib import asynccontextmanager, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from threading import BoundedSemaphore
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, SecretStr, model_validator
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / 'Frontend/PaperSystem/dist'
ACTIONS = {'advance': 0, 'mode': 1, 'select': 2, 'restart': 3, 'feed': 4, 'audit_fault': 5,
           'storage_fault': 6, 'unknown_next': 7, 'discard_unknown': 8, 'unverify_day': 9, 'close_all': 10,
           'execution_fault_next': 11, 'cancel_pending': 12, 'amend_pending': 13, 'observe_fiction': 14,
           'hold_venue': 15, 'cancel_all_pending': 16, 'retry_rejected': 17,
           'day_clock': 18, 'day_fault_next': 19, 'report_deposit': 20, 'report_withdrawal': 21}
SCENARIOS = ('trend', 'range', 'shock', 'spread')
NAMES = ('EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'USDCAD', 'AUDUSD', 'NZDUSD', 'XAUUSD', 'BTCUSD', 'ETHUSD')
POLICY = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'"


class Action(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    kind: Literal['advance', 'mode', 'select', 'restart', 'feed', 'audit_fault', 'storage_fault', 'unknown_next', 'discard_unknown', 'unverify_day', 'close_all', 'execution_fault_next', 'cancel_pending', 'amend_pending', 'observe_fiction', 'hold_venue', 'cancel_all_pending', 'retry_rejected', 'day_clock', 'day_fault_next', 'report_deposit', 'report_withdrawal']
    value: StrictInt = 0

    @model_validator(mode='after')
    def bounds(self):
        if self.kind == 'advance':
            valid = 1 <= self.value <= 60
        elif self.kind == 'select':
            valid = 0 <= self.value <= 9
        elif self.kind in ('cancel_pending', 'amend_pending', 'observe_fiction', 'retry_rejected'):
            valid = 1 <= self.value <= 16
        elif self.kind in ('report_deposit', 'report_withdrawal'):
            valid = 1 <= self.value <= 10000000
        elif self.kind == 'day_fault_next':
            valid = 1 <= self.value <= 5
        elif self.kind == 'execution_fault_next':
            valid = 1 <= self.value <= 6
        elif self.kind in ('mode', 'feed', 'hold_venue', 'day_clock'):
            valid = self.value in (0, 1)
        else:
            valid = self.value == 0
        if not valid:
            raise ValueError('Invalid command argument')
        return self


class Experiment(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    scenario: Literal['trend', 'range', 'shock', 'spread'] = 'trend'
    decision_profile: Literal['baseline', 'multiframe_research'] = 'baseline'
    execution_profile: Literal['immediate', 'supplied_lifecycle'] = 'immediate'
    day_profile: Literal['legacy', 'boundary_replay'] = 'legacy'
    seed: StrictInt = Field(default=7, ge=0, le=9999)
    initial_cents: StrictInt = Field(default=100000, ge=100, le=10000000)
    actions: list[Action] = Field(default_factory=list, max_length=64)

    @model_validator(mode='after')
    def time_bound(self):
        if self.day_profile == 'boundary_replay' and self.execution_profile != 'supplied_lifecycle':
            raise ValueError('Boundary replay requires the supplied lifecycle profile')
        if self.day_profile != 'boundary_replay' and any(ACTIONS[a.kind] >= 18 for a in self.actions):
            raise ValueError('Day commands require the boundary replay profile')
        if self.execution_profile != 'supplied_lifecycle' and any(ACTIONS[a.kind] >= 11 for a in self.actions):
            raise ValueError('Execution commands require the supplied lifecycle profile')
        if sum(a.value for a in self.actions if a.kind == 'advance') > 1800:
            raise ValueError('Experiment exceeds 1800 synthetic seconds')
        return self


class ReplayExperiment(Experiment):
    # 64 user commands plus at most 64 service-recovery restart commands.
    # Public stateless evaluation retains its original 64-command boundary.
    actions: list[Action] = Field(default_factory=list, max_length=128)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate key')
    return result


class NativePaper:
    def __init__(self, executable: Path):
        self.executable = executable.resolve()
        self.digest = sha256(self.executable.with_suffix('.cpp').read_bytes()).hexdigest()
        self.binary_digest = sha256(self.executable.read_bytes()).hexdigest()
        self.slots = BoundedSemaphore(2)

    def evaluate(self, experiment: Experiment):
        if not self.slots.acquire(blocking=False):
            raise HTTPException(429, 'Paper engine busy')
        try:
            # Fixed executable only; no shell, path, symbol or source supplied by clients.
            if sha256(self.executable.read_bytes()).hexdigest() != self.binary_digest:
                raise HTTPException(503, 'Paper engine changed; restart service')
            lines = [f'{experiment.initial_cents} {SCENARIOS.index(experiment.scenario)} {experiment.seed} {len(experiment.actions)} {int(experiment.decision_profile == 'multiframe_research') + 2 * int(experiment.execution_profile == 'supplied_lifecycle') + 4 * int(experiment.day_profile == 'boundary_replay')}']
            lines += [f'{ACTIONS[a.kind]} {a.value}' for a in experiment.actions]
            completed = subprocess.run([str(self.executable)], input='\n'.join(lines)+'\n', capture_output=True,
                                       text=True, timeout=6, check=False)
            if completed.returncode == 3:
                raise HTTPException(409, 'Command refused by native Paper state')
            if completed.returncode or completed.stderr or len(completed.stdout) > 512000:
                raise HTTPException(503, 'Native Paper check failed')
            state = json.loads(completed.stdout)
            if state.get('order_capability') is not False or state.get('broker_connected') is not False:
                raise HTTPException(503, 'Non-sending contract failed')
            return {'kernel_sha256': self.digest, 'command_sequence': len(experiment.actions),
                    'experiment': experiment.model_dump(), 'state': state,
                    'result_sha256': sha256(canonical(state).encode()).hexdigest()}
        except subprocess.TimeoutExpired:
            raise HTTPException(503, 'Native Paper time limit exceeded') from None
        except (OSError, ValueError):
            raise HTTPException(503, 'Native Paper unavailable or invalid output') from None
        finally:
            self.slots.release()


from .paper_storage import PaperFile, PaperStorageError, verify_schema


class Archive:
    def __init__(self, path: Path):
        self.file = PaperFile(path, 'Paper archive')
        self.path = self.file.path
        self.inventory = None
        try:
            with self.connect(initialise=self.file.created):
                pass
        except BaseException:
            self.close()
            raise

    def close(self):
        self.file.close()

    def registry(self, db):
        verify_schema(db, {'paper_runs': (
            [('id','TEXT',0,None,1),('inputs','TEXT',1,None,0),('result','TEXT',1,None,0),
             ('digest','TEXT',1,None,0),('kernel','TEXT',1,None,0)], [('id',)])}, 0)
        rows = db.execute('SELECT id,inputs,result,digest,kernel FROM paper_runs LIMIT 33').fetchall()
        if len(rows) > 32:
            raise ValueError('Archive capacity mismatch')
        for row in rows:
            if (not all(isinstance(v, str) for v in row) or re.fullmatch('[a-f0-9]{32}', row[0]) is None
                    or len(row[1]) > 32768 or len(row[2]) > 512000
                    or any(re.fullmatch('[a-f0-9]{64}', value) is None for value in row[3:])):
                raise ValueError('Archive row contract mismatch')
            ReplayExperiment.model_validate(json.loads(row[1], object_pairs_hook=unique_object))
        return {r[0]: sha256(canonical(r).encode()).hexdigest() for r in rows}

    @contextmanager
    def connect(self, initialise=False):
        with self.file.mutex:
            def validate(db):
                try:
                    before = self.registry(db)
                    if self.inventory is not None and before != self.inventory:
                        raise ValueError('Archive inventory changed outside service')
                except (ValueError, sqlite3.DatabaseError):
                    self.file.refuse('schema/inventory continuity mismatch')
            def create(db):
                db.execute('CREATE TABLE paper_runs (id TEXT PRIMARY KEY, inputs TEXT NOT NULL, result TEXT NOT NULL, digest TEXT NOT NULL, kernel TEXT NOT NULL)')
            with self.file.transaction(validate, create if initialise else None) as db:
                yield db
                after = self.registry(db)
            self.inventory = after

    def save(self, result):
        identity = uuid4().hex
        with self.connect() as db:
            if db.execute('SELECT count(*) FROM paper_runs').fetchone()[0] >= 32:
                raise HTTPException(507, 'Synthetic archive full (32); no records were overwritten')
            db.execute('INSERT INTO paper_runs VALUES (?,?,?,?,?)', (identity, canonical(result['experiment']),
                       canonical(result['state']), result['result_sha256'], result['kernel_sha256']))
        return identity

    def list(self):
        with self.connect() as db:
            rows = db.execute('SELECT id,inputs,digest,kernel FROM paper_runs ORDER BY rowid DESC LIMIT 32').fetchall()
        return [{'id': r[0], 'experiment': json.loads(r[1]), 'result_sha256': r[2], 'kernel_sha256': r[3]} for r in rows]

    def read(self, identity, kernel):
        with self.connect() as db:
            row = db.execute('SELECT inputs,result,digest,kernel FROM paper_runs WHERE id=?', (identity,)).fetchone()
        if not row:
            raise HTTPException(404, 'Saved experiment not found')
        try:
            experiment = ReplayExperiment.model_validate(json.loads(row[0]))
            state = json.loads(row[1])
            if sha256(canonical(state).encode()).hexdigest() != row[2] or row[3] != kernel.digest:
                raise ValueError('Integrity/source mismatch')
            rebuilt = kernel.evaluate(experiment)
            if canonical(rebuilt['state']) != canonical(state):
                raise ValueError('Replay mismatch')
            return dict(rebuilt, archive_id=identity, replay_verified=True)
        except (ValueError, TypeError, KeyError):
            raise HTTPException(409, 'Saved experiment integrity/source/replay mismatch') from None


def create_paper_app(executable: Path, frontend_dir: Path = DIST, archive_path: Path | None = None, workspace_path: Path | None = None, access=None):
    if access is not None and workspace_path is None:
        raise ValueError('Secured Paper requires durable workspaces')
    kernel = NativePaper(executable)
    archive = Archive(archive_path) if archive_path is not None else None
    @asynccontextmanager
    async def lifespan(app):
        store = None
        try:
            if workspace_path is not None:
                from .paper_workspace import WorkspaceStore
                store = await run_in_threadpool(WorkspaceStore, workspace_path, kernel)
                app.state.paper_workspace = store
            yield
        finally:
            if store is not None:
                store.close()
            if archive is not None:
                archive.close()
            if access is not None:
                access.close()

    app = FastAPI(title='Tickframe Native Paper Workbench', docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    dist = frontend_dir.resolve()

    def same_origin(request):
        try:
            origins = request.headers.getlist('origin')
            hosts = request.headers.getlist('host')
            if len(origins) != 1 or len(hosts) != 1:
                return False
            value = urlsplit(origins[0])
            return (value.scheme in ('http', 'https') and value.netloc == hosts[0]
                    and not value.path and not value.query and not value.fragment and value.username is None)
        except ValueError:
            return False

    def session_token(request):
        values = request.headers.getlist('cookie')
        matches = re.findall(r'(?:^|;\s*)'+re.escape(access.cookie)+r'=([^;]*)', '; '.join(values))
        return matches[0] if len(matches) == 1 else None

    if access is not None:
        from .security.paper_access import AccessError

        @app.exception_handler(AccessError)
        async def access_error(request, error):
            return JSONResponse({'detail': error.message}, status_code=error.status)

    @app.middleware('http')
    async def boundary(request: Request, call_next):
        try:
            if request.method not in ('GET', 'HEAD', 'POST'):
                response = JSONResponse({'detail': 'Method not available'}, status_code=405)
            elif access is not None and (request.url.netloc != access.netloc or request.url.scheme != ('https' if access.secure else 'http')
                  or (not access.secure and (request.client is None or request.client.host not in ('127.0.0.1','::1')))):
                response = JSONResponse({'detail': 'Configured access origin required'}, status_code=403)
            elif request.method == 'POST' and (not same_origin(request) or (access is not None and request.headers.get('origin') != access.origin)):
                response = JSONResponse({'detail': 'Same-origin requests required'}, status_code=403)
            elif access is not None and request.headers.get('origin') is not None and request.headers.getlist('origin') != [access.origin]:
                response = JSONResponse({'detail': 'Configured access origin required'}, status_code=403)
            else:
                if access is not None and request.url.path.startswith('/api/paper/') and request.url.path not in (
                    '/api/paper/access/status','/api/paper/access/login','/api/paper/access/verify'):
                    token = session_token(request)
                    request.state.operator = await run_in_threadpool(access.authorize, token)
                    request.state.access_token = token
                    if request.method == 'POST':
                        from hmac import compare_digest
                        csrf = request.headers.getlist('x-paper-csrf')
                        if len(csrf) != 1 or re.fullmatch(r'[a-f0-9]{64}', csrf[0]) is None or not compare_digest(csrf[0], access.csrf(token)):
                            raise AccessError('CSRF verification required', 403)
                response = await call_next(request)
        except Exception as error:
            if access is not None and isinstance(error, AccessError):
                response = JSONResponse({'detail': error.message}, status_code=error.status)
            elif isinstance(error, (sqlite3.Error, OSError)):
                response = JSONResponse({'detail': 'Paper storage/access unavailable; no anonymous fallback'}, status_code=503)
            else:
                raise
        response.headers.update({'Cache-Control': 'no-store', 'Content-Security-Policy': POLICY + ("; frame-ancestors 'none'" if access is not None else ''),
                                 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer'})
        if access is not None:
            response.headers['X-Frame-Options'] = 'DENY'
        return response

    @app.exception_handler(PaperStorageError)
    async def continuity_error(request, error):
        return JSONResponse({'detail': error.detail, 'storage_fault': error.scope}, status_code=503)

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request, error):
        return JSONResponse({'detail': 'Synthetic archive unavailable'}, status_code=503)

    async def parse(request, model=Experiment):
        if request.headers.get('content-type', '').split(';')[0] != 'application/json':
            raise HTTPException(415, 'JSON required')
        data = bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data) > 32768:
                raise HTTPException(413, 'Experiment input too large')
        try:
            return model.model_validate(json.loads(data, object_pairs_hook=unique_object))
        except (ValueError, TypeError):
            raise HTTPException(422, 'Invalid bounded synthetic experiment') from None

    async def fresh_entry(request, actions):
        if access is not None and any(a.kind == 'mode' and a.value == 1 for a in actions):
            await run_in_threadpool(access.authorize, request.state.access_token, recent=True)

    @app.get('/api/paper/access/status')
    async def access_status(request: Request):
        if access is None:
            return {'enabled': False, 'profile': 'public_fiction', 'authenticated': False}
        token = session_token(request)
        try:
            identity = await run_in_threadpool(access.authorize, token)
        except AccessError as error:
            if error.status != 401:
                raise
            return {'enabled': True, 'authenticated': False, 'profile': 'local_operator'}
        return {'enabled': True, 'authenticated': True, 'profile': 'local_operator',
                **identity, 'csrf': access.csrf(token)}

    if access is not None:
        class LoginInput(BaseModel):
            model_config = ConfigDict(extra='forbid', strict=True)
            username: str = Field(min_length=1, max_length=32, pattern=r'^[a-z0-9_.-]+$')
            password: SecretStr = Field(min_length=16, max_length=128)

        class VerifyInput(BaseModel):
            model_config = ConfigDict(extra='forbid', strict=True)
            challenge: str = Field(pattern=r'^[A-Za-z0-9_-]{43}$')
            code: str = Field(pattern=r'^[0-9]{6}$')

        class CodeInput(BaseModel):
            model_config = ConfigDict(extra='forbid', strict=True)
            code: str = Field(pattern=r'^[0-9]{6}$')

        @app.post('/api/paper/access/login')
        async def access_login(request: Request):
            data = await parse(request, LoginInput)
            challenge = await run_in_threadpool(access.login, data.username, data.password.get_secret_value())
            return {'challenge': challenge, 'second_factor_required': True}

        @app.post('/api/paper/access/verify')
        async def access_verify(request: Request):
            data = await parse(request, VerifyInput)
            token = await run_in_threadpool(access.complete, data.challenge, data.code)
            identity = await run_in_threadpool(access.authorize, token)
            response = JSONResponse({'authenticated': True, **identity, 'csrf': access.csrf(token)})
            response.set_cookie(access.cookie, token, max_age=1800, secure=access.secure, httponly=True, samesite='strict', path='/')
            return response

        @app.post('/api/paper/access/reauthenticate')
        async def access_reauthenticate(request: Request):
            data = await parse(request, CodeInput)
            await run_in_threadpool(access.reauthenticate, request.state.access_token, data.code)
            return {'verified': True, **await run_in_threadpool(access.authorize, request.state.access_token)}

        @app.post('/api/paper/access/logout')
        async def access_logout(request: Request):
            logged = await run_in_threadpool(access.logout, request.state.access_token)
            response = JSONResponse({'revoked': True, 'security_audit_recorded': logged})
            response.delete_cookie(access.cookie, path='/', secure=access.secure, httponly=True, samesite='strict')
            return response

        @app.get('/api/paper/access/history')
        async def access_history(request: Request):
            return {'events': await run_in_threadpool(access.history, request.state.access_token)}

    @app.get('/api/paper/config')
    def config():
        return {'data_source': 'synthetic_native_paper', 'kernel_sha256': kernel.digest, 'archive_available': archive is not None, 'workspace_available': workspace_path is not None,
                'decision_profiles': ['baseline', 'multiframe_research'], 'instruments': NAMES, 'scenarios': SCENARIOS, 'modes': ['Off', 'Paper'], 'order_capability': False, 'operator_access': access is not None,
                'limits': {'individual_percent': 10, 'aggregate_percent': 40, 'margin_percent': 70, 'drawdown_percent': 40,
                           'target_multiple': 16, 'positions': 5, 'intent_rows': 32, 'commands': 64, 'seconds': 1800},
                'qualification': 'Supplied-data baseline/research profiles only; no qualified strategy, calibrated probability or performance claim.'}

    @app.get('/api/paper/storage')
    def storage_status():
        def probe(store, workspace=False):
            if store is None:
                return {'status': 'disabled'}
            try:
                rows = store.list()
                return {'status': 'verified',
                        'records': len(rows['workspaces']) if workspace else len(rows),
                        'frozen_datasets': sum(r['frozen'] for r in rows['workspaces']) if workspace else 0}
            except (HTTPException, sqlite3.Error, OSError, ValueError, TypeError):
                return {'status': 'frozen', 'reason': 'Storage continuity unavailable; no automatic reset or retry'}
        return {'scope': 'local_supplied_fiction', 'order_capability': False,
                'workspace': probe(getattr(app.state, 'paper_workspace', None), True),
                'archive': probe(archive),
                'qualification': 'Current file/schema/registry checks only; not full dataset replay, backup or authenticated anti-rollback.'}

    @app.post('/api/paper/evaluate')
    async def evaluate(request: Request):
        experiment = await parse(request)
        await fresh_entry(request, experiment.actions)
        return await run_in_threadpool(kernel.evaluate, experiment)

    if archive is not None:
        @app.get('/api/paper/archive')
        def list_archive():
            return {'runs': archive.list(), 'scope': 'anonymous_synthetic_only', 'capacity': 32}

        @app.post('/api/paper/archive')
        async def save_archive(request: Request):
            experiment = await parse(request, ReplayExperiment)
            result = await run_in_threadpool(kernel.evaluate, experiment)
            return {'id': await run_in_threadpool(archive.save, result), 'result_sha256': result['result_sha256']}

        @app.get('/api/paper/archive/{identity}')
        def read_archive(identity: str):
            if not re.fullmatch('[a-f0-9]{32}', identity):
                raise HTTPException(404)
            return archive.read(identity, kernel)

    if workspace_path is not None:
        from .paper_workspace import CreateWorkspace, WorkspaceCommand

        def workspace_id(identity):
            if not re.fullmatch('[a-f0-9]{32}', identity):
                raise HTTPException(404, 'Paper workspace not found')
            return identity

        @app.get('/api/paper/workspaces')
        def workspaces():
            return app.state.paper_workspace.list()

        @app.post('/api/paper/workspaces')
        async def new_workspace(request: Request):
            command = await parse(request, CreateWorkspace)
            return await run_in_threadpool(app.state.paper_workspace.create, command)

        @app.get('/api/paper/workspace/{identity}')
        def read_workspace(identity: str):
            return app.state.paper_workspace.get(workspace_id(identity))

        @app.get('/api/paper/workspace/{identity}/journal')
        def workspace_journal(identity: str):
            return app.state.paper_workspace.get(workspace_id(identity), journal=True)

        @app.post('/api/paper/workspace/{identity}/commands')
        async def apply_workspace(identity: str, request: Request):
            command = await parse(request, WorkspaceCommand)
            await fresh_entry(request, command.actions)
            return await run_in_threadpool(app.state.paper_workspace.apply, workspace_id(identity), command)

    @app.get('/')
    def home():
        path = dist/'index.html'
        if path.is_symlink() or not path.is_file():
            raise HTTPException(503, 'Build the PaperSystem frontend first')
        return FileResponse(path, media_type='text/html')

    @app.get('/assets/{name}')
    def asset(name: str):
        if not re.fullmatch(r'[a-zA-Z0-9_-]+\.(js|css|svg|woff2)', name) or (dist/'assets').is_symlink():
            raise HTTPException(404)
        path = dist/'assets'/name
        if path.is_symlink() or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernel', type=Path, required=True)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=5188)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--workspace', type=Path, help='Opt-in Linux supplied-fiction durable workspace journal')
    parser.add_argument('--access-db', type=Path, help='Opt-in provisioned POSIX local operator database')
    parser.add_argument('--access-key', type=Path, help='Owner-only AES-GCM key file, never a password argument')
    parser.add_argument('--access-origin', help='Exact approved security origin; HTTP only on 127.0.0.1')
    args = parser.parse_args()
    configured = (args.access_db is not None, args.access_key is not None, args.access_origin is not None)
    if any(configured) and not all(configured):
        parser.error('All access options are required; no insecure fallback')
    access = None
    if all(configured):
        if args.host != '127.0.0.1' or args.workspace is None:
            parser.error('Secured local Paper must bind loopback and use durable workspaces')
        from .security.paper_access import PaperAccess
        access = PaperAccess(args.access_db, args.access_key, args.access_origin)
    import uvicorn
    uvicorn.run(create_paper_app(args.kernel, archive_path=args.archive, workspace_path=args.workspace, access=access), host=args.host, port=args.port)


if __name__ == '__main__':
    main()
