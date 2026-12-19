#!/usr/bin/env python3
"""Operational CLI for Tickframe SQLite migrations, online backups, retention pruning & health checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Backend"))

from app.platform.database import TickframeDatabase


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Tickframe DB & health operations CLI.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_mig = sub.add_parser("migrate", help="Create/upgrade relational SQLite schema")
    p_mig.add_argument("--db", required=True)

    p_bkp = sub.add_parser("backup", help="Create atomic online SQLite backup with SHA-256 digest")
    p_bkp.add_argument("--db", required=True)
    p_bkp.add_argument("--out", required=True)

    p_prn = sub.add_parser("prune", help="Prune telemetry & audit tables to configured retention limits")
    p_prn.add_argument("--db", required=True)
    p_prn.add_argument("--telemetry-max", type=int, default=50000)
    p_prn.add_argument("--audit-max", type=int, default=100000)

    p_hlt = sub.add_parser("health", help="Probe /api/v1/health and enforce DEMO-ONLY lock")
    p_hlt.add_argument("--url", default="http://127.0.0.1:8080/api/v1/health")

    args = parser.parse_args()
    if args.cmd == "migrate":
        db = TickframeDatabase(args.db)
        with db.connect() as conn:
            tables = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
        print(json.dumps({"ok": True, "db": str(db.db_path), "table_count": len(tables), "tables": tables}, indent=2))
        return 0

    if args.cmd == "backup":
        db = TickframeDatabase(args.db)
        dest = db.backup_to(args.out)
        print(json.dumps({"ok": True, "backup_path": str(dest), "size_bytes": dest.stat().st_size, "sha256": sha256_file(dest)}, indent=2))
        return 0

    if args.cmd == "prune":
        db = TickframeDatabase(args.db)
        res = db.prune_retention(telemetry_max_rows=args.telemetry_max, audit_max_rows=args.audit_max)
        print(json.dumps({"ok": True, **res}, indent=2))
        return 0

    if args.cmd == "health":
        with urllib.request.urlopen(args.url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        ok = resp.status == 200 and data.get("status") == "ok" and data.get("live_trading_locked") is True
        print(json.dumps({"ok": ok, "response": data}, indent=2))
        return 0 if ok else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
