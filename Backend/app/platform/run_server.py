"""Runnable entrypoint for the Tickframe Operational Backend (DEMO/SIMULATED only)."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.platform.database import TickframeDatabase
from app.platform.demo_simulator import LiveDemoSimulator
from app.platform.http_server import create_http_server
from app.platform.service import TickframePlatformService


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tickframe Operational Backend (DEMO-ONLY).")
    parser.add_argument("--host", default=os.environ.get("TICKFRAME_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("TICKFRAME_PORT", "8080")))
    parser.add_argument("--db", default=os.environ.get("TICKFRAME_DB_PATH", "LocalData/tickframe_platform.db"))
    parser.add_argument("--static-dir", default=os.environ.get("TICKFRAME_STATIC_DIR", "../Frontend/dist"))
    parser.add_argument("--bootstrap-user", default=os.environ.get("TICKFRAME_BOOTSTRAP_USER", ""))
    parser.add_argument("--bootstrap-password", default=os.environ.get("TICKFRAME_BOOTSTRAP_PASSWORD", ""))
    parser.add_argument("--simulate", action="store_true", help="Run continuous SIMULATED EA loop in background")
    args = parser.parse_args()

    db = TickframeDatabase(args.db)
    svc = TickframePlatformService(db)
    if args.bootstrap_user and args.bootstrap_password:
        try:
            svc.create_user(args.bootstrap_user, args.bootstrap_password, role="OWNER", enable_totp=False)
            print(f"[bootstrap] created OWNER user '{args.bootstrap_user}'")
        except Exception:
            pass

    static_path = Path(args.static_dir)
    if not static_path.is_absolute():
        static_path = (ROOT / static_path).resolve()
    if not static_path.is_dir():
        fallback = Path(__file__).resolve().parent / "static"
        static_path = fallback if fallback.is_dir() else None

    sim = None
    if args.simulate:
        sim = LiveDemoSimulator(svc)
        sim.start()
        print("[simulator] LiveDemoSimulator active (SIMULATED source, DEMO-ONLY)")

    server = create_http_server(args.host, args.port, svc, static_dir=static_path)
    print(f"Tickframe Operational Backend (DEMO-ONLY) listening on http://{args.host}:{args.port} (db={args.db}, ui={static_path})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if sim is not None:
            sim.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
