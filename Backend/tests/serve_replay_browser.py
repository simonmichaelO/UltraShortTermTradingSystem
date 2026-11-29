"""Playwright child: use an ephemeral directory, never the operator's archive."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.offline_replay import REPLAY_DIST, arena_preview, create_replay_app  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', required=True, type=int)
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='tickframe-browser-test-') as folder:
        app = arena_preview() if args.preview else create_replay_app(REPLAY_DIST, archive_path=Path(folder) / 'test.sqlite3')
        uvicorn.run(app, host='127.0.0.1', port=args.port, proxy_headers=False, access_log=False)


if __name__ == '__main__':
    main()
