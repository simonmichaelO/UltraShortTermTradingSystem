"""Pytest wrapper for Milestone 5 End-to-End DEMO/SIMULATED Platform Runner."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Tools"))

from demo_simulation_runner import run_end_to_end_simulation


def test_end_to_end_demo_simulation_all_scenarios_pass():
    report = run_end_to_end_simulation(steps=8, verify_native=True)
    assert report["passed"] is True
    assert report["source"] == "SIMULATED"
    assert report["live_trading_locked"] is True
    assert report["scenarios"]["live_refusal"]["error"] == "LIVE_TRADING_LOCKED"
    assert report["scenarios"]["commands_confirmed"] == [
        "SET_PAPER_SIM",
        "SET_INSTRUMENT",
        "SET_DEMO_CONTROLLED",
        "EMERGENCY_STOP",
        "CLEAR_EMERGENCY",
    ]
    assert report["scenarios"]["disconnect_detected"] is True
    assert report["scenarios"]["reconnected"] is True
    assert report["scenarios"]["manual_position_preserved_on_emergency_stop"] is True
    assert report["scenarios"]["overall_shutdown_false"] is True
