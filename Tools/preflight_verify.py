#!/usr/bin/env python3
"""Master Pre-Flight Verification Suite for Tickframe (DEMO-ONLY).

Runs all 10 engineering verification gates across EA, Bridge Protocol v1,
Operational Backend, E2E Simulation, Native C++17 EA Bridge, Offline Validation,
Frontend, Ops DB CLI, Frozen Deliverables SHA-256, and Secret Hygiene.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_step(label: str, cmd: list[str], cwd: Path = ROOT, env_extra: dict[str, str] | None = None) -> None:
    print(f"\n[CHECK] {label}")
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr)
        raise SystemExit(f"PREFLIGHT FAILED at step: {label}")
    lines = [ln for ln in (proc.stdout.strip().splitlines() if proc.stdout else []) if ln.strip()]
    tail = lines[-2:] if len(lines) >= 2 else lines
    for ln in tail:
        print("  ", ln)


def check_frontend_static() -> None:
    print("\n[CHECK] Frontend Static Import & Syntax Balance")
    for rel in [
        "Frontend/src/main.jsx",
        "Frontend/src/OperationalApp.jsx",
        "Frontend/src/services/platform-api.js",
        "Frontend/vite.config.js",
    ]:
        p = ROOT / rel
        txt = p.read_text(encoding="utf-8")
        assert txt.count("{") == txt.count("}"), f"Unbalanced braces in {rel}"
        assert txt.count("(") == txt.count(")"), f"Unbalanced parens in {rel}"
        assert txt.count("[") == txt.count("]"), f"Unbalanced brackets in {rel}"
        for m in re.finditer(r"from\s+['\"](\.[^'\"]+)['\"]", txt):
            target = (p.parent / m.group(1)).resolve()
            assert target.exists(), f"Missing relative import {m.group(1)} in {rel}"
    print("   STATIC_FRONTEND_CHECK PASS")


def check_secret_hygiene() -> None:
    print("\n[CHECK] Git Secret Hygiene (no .env / private keys tracked)")
    proc = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, check=True)
    tracked = proc.stdout.splitlines()
    for f in tracked:
        name = Path(f).name
        if name == ".env" or name.endswith(".pem") or name.endswith(".key"):
            raise SystemExit(f"PREFLIGHT FAILED: sensitive file tracked in git: {f}")
    print(f"   SECRET_HYGIENE PASS ({len(tracked)} tracked files clean)")


def main() -> int:
    run_step("1. MQL5 Portability & Safety Audit", [sys.executable, "Tools/check_mql5_portability.py"])
    run_step("2. Milestone 1 Operational Runtime & Execution Adapter (C++17 + 14 mutations)", [sys.executable, "EA/Tests/Stage2RecoveryOwner/check_operational_runtime.py"])
    run_step("3. Milestone 2 Bridge Protocol v1 (C++17 + 6 mutations)", [sys.executable, "EA/Tests/Stage2RecoveryOwner/check_bridge_protocol.py"])
    run_step("4. Preserved Compile-Only Foundation Safety Guards", [sys.executable, "-m", "unittest", "discover", "-s", "EA/Tests/Stage2Foundation", "-q"])
    run_step(
        "5. Backend, E2E Simulation & Compiled Native C++17 EA Bridge (pytest)",
        [sys.executable, "-m", "pytest", "-q", "Backend/tests/test_platform_backend.py", "Backend/tests/test_end_to_end_simulation.py"],
        env_extra={"PYTHONPATH": "Backend"},
    )
    run_step(
        "6. Offline Backtest, Walk-Forward OOS & Monte Carlo Validation Suite (pytest)",
        [sys.executable, "-m", "pytest", "-q", "Validation/tests/test_validation_suite.py"],
        env_extra={"PYTHONPATH": "."},
    )
    run_step("7. Frontend Unit Tests (Node)", ["npm", "test"], cwd=ROOT / "Frontend")
    check_frontend_static()

    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "preflight.db"
        bkp = Path(tmp) / "preflight_backup.db"
        run_step("8a. Ops DB Migrate", [sys.executable, "Tools/ops_db_tool.py", "migrate", "--db", str(db)])
        run_step("8b. Ops DB Online Backup", [sys.executable, "Tools/ops_db_tool.py", "backup", "--db", str(db), "--out", str(bkp)])
        run_step("8c. Ops DB Retention Prune", [sys.executable, "Tools/ops_db_tool.py", "prune", "--db", str(db)])

    run_step("9. Frozen Deliverables SHA-256 Digests", ["sha256sum", "-c", "LocalData/DELIVERABLE-DIGESTS.sha256"])
    check_secret_hygiene()
    print("\n============================================================")
    print("TICKFRAME PRE-FLIGHT VERIFICATION: ALL 10 GATES PASSED (DEMO-ONLY)")
    print("============================================================")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
