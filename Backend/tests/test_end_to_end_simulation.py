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


def test_compiled_native_cpp_ea_to_backend_bridge():
    from native_ea_e2e_bridge_test import run_native_ea_backend_bridge_test

    res = run_native_ea_backend_bridge_test()
    assert res["passed"] is True
    assert res["native_commands_confirmed"] == 4
    assert res["replay_rejected_by_native_ea"] is True
    assert res["live_auto_rejected_by_native_ea"] is True
    assert res["final_selected_instrument"] == 7
    assert res["final_runtime_mode"] == "OFF"
