"""Isolated Tickframe replay API and same-origin built frontend. There is no broker adapter."""

import json
import os
from pathlib import Path
import re

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.replay.engine import HOLD_SECONDS, LOOKBACK, MAX_SPREAD_POINTS, replay
from app.replay.market import INSTRUMENTS, SCENARIOS
from app.replay.model import DATA_SOURCE, ENGINE_VERSION, ReplayInput, SCHEMA_VERSION, TAPE_SECONDS, TAPE_START_UTC
from app.replay.risk import AGGREGATE_BPS, DRAWDOWN_BPS, MARGIN_BPS, SINGLE_BPS, TARGET_MULTIPLE
from app.replay.store import ArchiveFull, ArchiveUnavailable, MAX_RUNS, ReplayArchive

ROOT = Path(__file__).resolve().parents[2]
REPLAY_DIST = ROOT / 'Frontend' / 'OfflineReplay' / 'dist'
DEFAULT_ARCHIVE = ROOT / 'LocalData' / 'OfflineReplay' / 'replay-runs.sqlite3'
PREFIX = '/api/v1/replay'
LOCAL_HOST = re.compile(r'(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?', re.IGNORECASE)
ASSET_NAME = re.compile(r'[a-zA-Z0-9_-]+\.(?:js|css|woff2|svg)')
MAX_SAVE_BYTES = 1024
INT_QUERY = {'seed', 'starting_equity_cents'}
ENVELOPE = {'schema_version': SCHEMA_VERSION, 'data_source': DATA_SOURCE}
CONTENT_POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
                  "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'")
HEADERS = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer'}


def _error(code: str, status: int) -> JSONResponse:
    return JSONResponse({'error': code}, status_code=status)


def _unique_object(fields: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(fields)
    if len(result) != len(fields):
        raise ValueError('Repeated replay input.')
    return result


def _query_inputs(request: Request) -> ReplayInput:
    # Only four small built-in inputs; no broker/time-series/strategy import or overrides.
    if len(request.scope['query_string']) > 180:
        raise ValueError('Input query too large.')
    fields: dict[str, str | int] = {}
    for key, item in request.query_params.multi_items():
        if key not in ReplayInput.model_fields or key in fields:
            raise ValueError('Unknown or repeated input.')
        if key in INT_QUERY:
            if re.fullmatch(r'[0-9]{1,10}', item) is None:
                raise ValueError('Expected an unsigned integer.')
            fields[key] = int(item)
        else:
            fields[key] = item
    return ReplayInput.model_validate(fields)


def create_replay_app(frontend_dir: Path, *, archive_path: Path | None = None) -> FastAPI:
    """Passing no archive installs no save or archive-read route at all."""
    archive = ReplayArchive(archive_path) if archive_path is not None else None
    dist = frontend_dir.resolve()
    assets = dist / 'assets'
    app = FastAPI(title='Tickframe Offline Replay', version=ENGINE_VERSION, openapi_url=None,
                  docs_url=None, redoc_url=None, redirect_slashes=False)
    headers = dict(HEADERS, **{'Content-Security-Policy': CONTENT_POLICY + ("; frame-ancestors 'none'" if archive else '')})

    @app.middleware('http')
    async def replay_boundary(request: Request, call_next):
        hosts = request.headers.getlist('host')
        if archive is not None and (
            request.client is None or request.client.host not in {'127.0.0.1', '::1'} or
            len(hosts) != 1 or LOCAL_HOST.fullmatch(hosts[0]) is None or
            any(h.startswith('x-forwarded-') or h in {'forwarded', 'x-real-ip'} for h in request.headers)
        ):
            response = _error('loopback_only', 403)
        else:
            response = await call_next(request)
        response.headers.update(headers)
        return response

    @app.get('/')
    def shell() -> FileResponse:
        path = dist / 'index.html'
        if path.is_symlink() or not path.is_file():
            raise HTTPException(503, 'Build the replay frontend first: npm run build:replay in Frontend.')
        return FileResponse(path, media_type='text/html')

    @app.get('/assets/{asset}')
    def built_asset(asset: str) -> FileResponse:
        if not ASSET_NAME.fullmatch(asset) or assets.is_symlink():
            raise HTTPException(404)
        path = assets / asset
        if path.is_symlink() or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)

    @app.get(f'{PREFIX}/config')
    def config():
        return {
            **ENVELOPE, 'engine_version': ENGINE_VERSION,
            'mode': 'loopback' if archive is not None else 'arena_preview', 'can_save_runs': archive is not None,
            'mt5_connection': 'not_configured', 'real_controls_available': False,
            'defaults': ReplayInput().model_dump(), 'instruments': list(INSTRUMENTS),
            'scenarios': [{'id': key, 'label': name, 'description': note} for key, (name, note) in SCENARIOS.items()],
            'tape': {'start_utc': TAPE_START_UTC, 'duration_seconds': TAPE_SECONDS},
            'limits': {'single_risk_bps': SINGLE_BPS, 'aggregate_risk_bps': AGGREGATE_BPS, 'margin_bps': MARGIN_BPS,
                       'drawdown_bps': DRAWDOWN_BPS, 'target_multiple': TARGET_MULTIPLE, 'max_runs': MAX_RUNS,
                       'lookback_seconds': LOOKBACK, 'max_spread_points': MAX_SPREAD_POINTS, 'hold_seconds': HOLD_SECONDS},
        }

    @app.get(f'{PREFIX}/result')
    def compute(request: Request):
        try:
            inputs = _query_inputs(request)
        except ValueError:
            return _error('invalid_replay_inputs', 422)
        return replay(inputs)

    if archive is not None:
        @app.get(f'{PREFIX}/runs')
        def saved_runs():
            try:
                exists, rows = archive.list_runs()
            except ArchiveUnavailable:
                return _error('archive_unavailable', 503)
            return {**ENVELOPE, 'storage': 'sqlite' if exists else 'not_created', 'runs': rows}

        @app.get(f'{PREFIX}/runs/{{run_id}}')
        def open_run(run_id: str):
            try:
                detail = archive.get_run(run_id)
            except ArchiveUnavailable:
                return _error('archive_unavailable', 503)
            return {**ENVELOPE, **detail.model_dump(mode='json')} if detail else _error('run_not_found', 404)

        @app.post(f'{PREFIX}/runs')
        async def save_run(request: Request):
            # Explicit first-party action from the loopback browser; no cookie or public write route.
            expected = f'http://{request.headers["host"].lower()}'
            origins = request.headers.getlist('origin')
            fetch_sites = request.headers.getlist('sec-fetch-site')
            if origins != [expected] or (fetch_sites and fetch_sites != ['same-origin']):
                return _error('same_origin_required', 403)
            content_types = request.headers.getlist('content-type')
            if len(content_types) != 1 or content_types[0].split(';', 1)[0].strip().lower() != 'application/json':
                return _error('json_body_required', 415)
            body = bytearray()
            try:
                async for chunk in request.stream():
                    if len(body) + len(chunk) > MAX_SAVE_BYTES:
                        return _error('save_body_too_large', 413)
                    body.extend(chunk)
            except ClientDisconnect:
                return _error('incomplete_save', 400)
            try:
                fields = json.loads(body.decode('utf-8'), object_pairs_hook=_unique_object)
                if not isinstance(fields, dict) or fields.keys() != ReplayInput.model_fields.keys():
                    raise ValueError('Save requires all replay inputs.')
                inputs = ReplayInput.model_validate(fields)
            except (ValueError, RecursionError):
                return _error('invalid_replay_inputs', 422)

            def persist():
                # Only a locally recomputed result can be written, never submitted quotes, fills or numbers.
                return archive.save(replay(inputs))

            try:
                created, info = await run_in_threadpool(persist)
            except ArchiveFull:
                return _error('archive_full', 409)
            except ArchiveUnavailable:
                return _error('archive_unavailable', 503)
            return JSONResponse({**ENVELOPE, 'created': created, 'run': info.model_dump(mode='json')},
                                status_code=201 if created else 200)

    return app


def from_environment() -> FastAPI:
    """Local only. Start the server with --host 127.0.0.1 --no-proxy-headers."""
    return create_replay_app(REPLAY_DIST, archive_path=Path(os.environ.get('TICKFRAME_REPLAY_DB') or DEFAULT_ARCHIVE))


def arena_preview() -> FastAPI:
    """Stateless synthetic calculator for Arena; ignores all disk overrides and has no archive."""
    return create_replay_app(REPLAY_DIST)
