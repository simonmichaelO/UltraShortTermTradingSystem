"""Durable supplied-fiction command journal, NOT native account recovery.

The fixed native-source kernel remains the only state reducer. SQLite stores full
bounded replay inputs/results. A startup replay followed by a committed native
restart revokes Paper entry request/selection before any state is served.
Hashes detect local corruption, not malicious rollback of the entire database.
Linux flock is deliberately required; there is no untested Windows fallback.
"""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .paper_system import Action, Experiment, ReplayExperiment, canonical, unique_object
from .paper_storage import PaperFile, verify_schema

MAX_WORKSPACES = 16
MAX_USER_COMMANDS = 64
MAX_RECOVERIES = 64
ZERO = '0' * 64


class CreateWorkspace(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    scenario: Literal['trend', 'range', 'shock', 'spread'] = 'trend'
    decision_profile: Literal['baseline', 'multiframe_research'] = 'baseline'
    execution_profile: Literal['immediate', 'supplied_lifecycle'] = 'immediate'
    day_profile: Literal['legacy', 'boundary_replay'] = 'legacy'
    seed: StrictInt = Field(default=7, ge=0, le=9999)
    initial_cents: StrictInt = Field(default=100000, ge=100, le=10000000)

    def experiment(self):
        return Experiment.model_validate(self.model_dump(exclude={'request_id'}))


class WorkspaceCommand(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    expected_revision: StrictInt = Field(ge=0, le=128)
    actions: list[Action] = Field(min_length=1, max_length=8)


class WorkspaceStore:
    def __init__(self, path: Path, kernel):
        self.kernel = kernel
        self.file = PaperFile(path, 'Paper workspace')
        self.path = self.file.path
        self.heads = None
        self.boot_id = uuid4().hex
        self.faults = {}
        self.global_fault = ''
        try:
            with self.transaction(initialise=self.file.created) as db:
                ids = {r[0] for r in db.execute('SELECT id FROM paper_workspace_heads')}
            for identity in sorted(ids):
                try:
                    with self.transaction() as db:
                        current, entries = self.read(db, identity)
                        recoveries = sum(e['kind'] == 'recovery' for e in entries)
                        if recoveries >= MAX_RECOVERIES:
                            raise ValueError('Workspace recovery capacity reached; no reset or eviction')
                        experiment = ReplayExperiment.model_validate(current['experiment'])
                        experiment.actions.append(Action(kind='restart'))
                        result = self.kernel.evaluate(experiment)
                        if result['state']['requested_mode'] != 'Off' or result['state']['selected'] != -1:
                            raise ValueError('Native cold-recovery authority contract failed')
                        self.append(db, identity, current['workspace']['revision'] + 1, current['workspace']['digest'],
                                    'recovery', self.boot_id, {'boot_id': self.boot_id}, result)
                except (ValueError, TypeError, KeyError, HTTPException) as error:
                    self.faults[identity] = self.safe_error(error)
        except (sqlite3.Error, ValueError, TypeError, KeyError, HTTPException) as error:
            self.global_fault = self.safe_error(error)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def safe_error(error):
        return str(error.detail) if isinstance(error, HTTPException) else str(error)

    def close(self):
        self.file.close()

    def registry(self, db):
        verify_schema(db, {
            'paper_workspace_heads': (
                [('id','TEXT',0,None,1),('revision','INTEGER',1,None,0),('digest','TEXT',1,None,0),
                 ('create_key','TEXT',1,None,0),('create_request','TEXT',1,None,0)],
                [('id',),('create_key',)]),
            'paper_workspace_journal': (
                [('id','TEXT',1,None,1),('revision','INTEGER',1,None,2),('request_id','TEXT',1,None,0),
                 ('entry','TEXT',1,None,0),('digest','TEXT',1,None,0)],
                [('id','revision'),('id','request_id')])}, 1)
        rows = db.execute('SELECT id,revision,digest,create_key,create_request FROM paper_workspace_heads LIMIT 17').fetchall()
        heads = {r[0]: tuple(r[1:]) for r in rows}
        ids = {r[0] for r in db.execute('SELECT DISTINCT id FROM paper_workspace_journal')}
        if set(heads) != ids or len(heads) > MAX_WORKSPACES:
            raise ValueError('Workspace registry/journal coverage mismatch')
        return heads

    @contextmanager
    def transaction(self, initialise=False):
        with self.file.mutex:
            self.available()
            self.file.check()
            db = None
            committing = False
            validated = False
            try:
                db = self.file.open()
                db.execute('PRAGMA synchronous=FULL')
                db.execute('BEGIN IMMEDIATE')
                if initialise:
                    db.execute('CREATE TABLE paper_workspace_heads (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, digest TEXT NOT NULL, create_key TEXT NOT NULL UNIQUE, create_request TEXT NOT NULL)')
                    db.execute('CREATE TABLE paper_workspace_journal (id TEXT NOT NULL, revision INTEGER NOT NULL, request_id TEXT NOT NULL, entry TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(id,revision), UNIQUE(id,request_id))')
                    db.execute('PRAGMA user_version=1')
                try:
                    before = self.registry(db)
                    if self.heads is not None and before != self.heads:
                        raise ValueError('Workspace committed registry changed outside service')
                except (ValueError, sqlite3.DatabaseError):
                    self.file.refuse('schema/registry continuity mismatch')
                validated = True
                yield db
                after = self.registry(db)
                self.file.check()
                committing = True
                db.commit()
                self.file.check()
                self.heads = after
            except BaseException as error:
                if db is not None:
                    try:
                        db.rollback()
                    except sqlite3.Error:
                        self.file.fault = 'rollback outcome unavailable'
                if committing:
                    self.file.fault = self.file.fault or 'commit outcome unavailable; reconcile retained request'
                if (not validated and isinstance(error, sqlite3.Error)
                        and getattr(error, 'sqlite_errorcode', None) not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)):
                    self.file.refuse('database open/schema unavailable')
                raise
            finally:
                if db is not None:
                    db.close()

    def available(self, identity=None):
        if self.global_fault or identity in self.faults:
            raise HTTPException(503, 'Paper workspace frozen: ' + (self.global_fault or self.faults[identity]))

    @staticmethod
    def append(db, identity, revision, prior, kind, request_id, request, result):
        entry = dict(schema_version=1, id=identity, revision=revision, prior=prior,
                     kind=kind, request_id=request_id, request=request, result=result)
        text = canonical(entry)
        digest = sha256(text.encode()).hexdigest()
        db.execute('INSERT INTO paper_workspace_journal VALUES (?,?,?,?,?)', (identity, revision, request_id, text, digest))
        if revision:
            changed = db.execute('UPDATE paper_workspace_heads SET revision=?,digest=? WHERE id=? AND revision=? AND digest=?',
                                 (revision, digest, identity, revision - 1, prior)).rowcount
            if changed != 1:
                raise ValueError('Workspace compare-and-swap failed')
        else:
            db.execute('INSERT INTO paper_workspace_heads VALUES (?,?,?,?,?)',
                       (identity, 0, digest, request_id, canonical(request)))
        return digest

    def read(self, db, identity):
        self.available(identity)
        head = db.execute('SELECT revision,digest,create_key,create_request FROM paper_workspace_heads WHERE id=?', (identity,)).fetchone()
        if head is None:
            raise HTTPException(404, 'Paper workspace not found')
        rows = db.execute('SELECT revision,request_id,entry,digest FROM paper_workspace_journal WHERE id=? ORDER BY revision LIMIT 130', (identity,)).fetchall()
        if not 1 <= len(rows) <= 129 or len(rows) != head[0] + 1:
            raise ValueError('Workspace journal coverage/capacity mismatch')
        prior = ZERO
        entries = []
        experiment = None
        user_commands = 0
        recoveries = 0
        for revision, row in enumerate(rows):
            seq, request_id, text, digest = row
            entry = json.loads(text, object_pairs_hook=unique_object)
            if seq != revision or canonical(entry) != text or sha256(text.encode()).hexdigest() != digest:
                raise ValueError('Workspace entry checksum/sequence mismatch')
            if set(entry) != {'schema_version', 'id', 'revision', 'prior', 'kind', 'request_id', 'request', 'result'}:
                raise ValueError('Workspace entry schema mismatch')
            if entry['schema_version'] != 1 or entry['id'] != identity or entry['revision'] != revision or entry['prior'] != prior or entry['request_id'] != request_id:
                raise ValueError('Workspace chain identity mismatch')
            if revision == 0:
                request = CreateWorkspace.model_validate(entry['request'])
                if entry['kind'] != 'create' or request.request_id != request_id or head[2] != request_id or head[3] != canonical(entry['request']):
                    raise ValueError('Workspace genesis identity mismatch')
                experiment = request.experiment().model_dump()
            elif entry['kind'] == 'command':
                request = WorkspaceCommand.model_validate(entry['request'])
                if request.request_id != request_id or request.expected_revision != revision - 1:
                    raise ValueError('Workspace command revision mismatch')
                experiment = dict(experiment, actions=experiment['actions'] + [a.model_dump() for a in request.actions])
                user_commands += len(request.actions)
            elif entry['kind'] == 'recovery':
                if entry['request'] != {'boot_id': request_id} or len(request_id) != 32:
                    raise ValueError('Workspace recovery identity mismatch')
                experiment = dict(experiment, actions=experiment['actions'] + [{'kind': 'restart', 'value': 0}])
                recoveries += 1
            else:
                raise ValueError('Unknown workspace journal transition')
            result = entry['result']
            if result['experiment'] != experiment or result['kernel_sha256'] != self.kernel.digest or result['command_sequence'] != len(experiment['actions']):
                raise ValueError('Workspace input/source identity mismatch')
            if sha256(canonical(result['state']).encode()).hexdigest() != result['result_sha256']:
                raise ValueError('Workspace native-result checksum mismatch')
            entries.append(entry)
            prior = digest
        if prior != head[1] or user_commands > MAX_USER_COMMANDS or recoveries > MAX_RECOVERIES:
            raise ValueError('Workspace head/bounds mismatch')
        replayed = self.kernel.evaluate(ReplayExperiment.model_validate(experiment))
        if canonical(replayed) != canonical(entries[-1]['result']):
            raise ValueError('Workspace native replay mismatch')
        replayed['workspace'] = dict(id=identity, revision=head[0], digest=head[1], user_commands=user_commands,
                                     recoveries=recoveries, replay_verified=True, scope='durable_supplied_fiction')
        return replayed, entries

    def guarded_read(self, db, identity):
        try:
            return self.read(db, identity)
        except (ValueError, KeyError, TypeError) as error:
            self.faults[identity] = self.safe_error(error)
            self.available(identity)

    def get(self, identity, journal=False):
        with self.transaction() as db:
            result, entries = self.guarded_read(db, identity)
            if journal:
                return {'workspace': result['workspace'], 'entries': entries,
                        'qualification': 'Local corruption detection and deterministic native replay; not authenticated anti-rollback or account recovery.'}
            return result

    def list(self):
        self.available()
        with self.transaction() as db:
            rows = db.execute('SELECT id,revision,digest FROM paper_workspace_heads ORDER BY rowid DESC LIMIT 16').fetchall()
            return {'workspaces': [dict(id=r[0], revision=r[1], digest=r[2], frozen=r[0] in self.faults) for r in rows], 'capacity': MAX_WORKSPACES}

    def create(self, request):
        self.available()
        experiment = request.experiment()
        with self.transaction() as db:
            previous = db.execute('SELECT id,create_request FROM paper_workspace_heads WHERE create_key=?', (request.request_id,)).fetchone()
            if previous:
                if previous[1] != canonical(request.model_dump()):
                    raise HTTPException(409, 'Workspace creation key reused with different inputs')
                result, _ = self.guarded_read(db, previous[0])
                result['receipt'] = dict(request_id=request.request_id, revision=0, duplicate=True)
                return result
            if db.execute('SELECT count(*) FROM paper_workspace_heads').fetchone()[0] >= MAX_WORKSPACES:
                raise HTTPException(507, 'Paper workspace capacity (16); nothing overwritten')
            identity = uuid4().hex
            result = self.kernel.evaluate(experiment)
            self.append(db, identity, 0, ZERO, 'create', request.request_id, request.model_dump(), result)
            result, _ = self.guarded_read(db, identity)
            result['receipt'] = dict(request_id=request.request_id, revision=0, duplicate=False)
            return result

    def apply(self, identity, request):
        with self.transaction() as db:
            current, entries = self.guarded_read(db, identity)
            for entry in entries:
                if entry['request_id'] == request.request_id:
                    if entry['kind'] != 'command' or entry['request'] != request.model_dump():
                        raise HTTPException(409, 'Command key reused with different inputs')
                    # Return CURRENT state, never the old pre-recovery Paper-authorising snapshot.
                    current['receipt'] = dict(request_id=request.request_id, revision=entry['revision'], duplicate=True)
                    return current
            if current['workspace']['revision'] != request.expected_revision:
                raise HTTPException(409, 'Stale workspace revision; refresh before issuing a new command')
            if current['workspace']['user_commands'] + len(request.actions) > MAX_USER_COMMANDS:
                raise HTTPException(409, 'Workspace command capacity (64); nothing overwritten')
            inputs = dict(current['experiment'], actions=current['experiment']['actions'] + [a.model_dump() for a in request.actions])
            result = self.kernel.evaluate(ReplayExperiment.model_validate(inputs))
            revision = current['workspace']['revision'] + 1
            self.append(db, identity, revision, current['workspace']['digest'], 'command', request.request_id, request.model_dump(), result)
            result, _ = self.guarded_read(db, identity)
            result['receipt'] = dict(request_id=request.request_id, revision=revision, duplicate=False)
            return result
