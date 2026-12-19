"""Tickframe sandbox-safe regression entry point. No MT5 or broker access.

Run from any directory: python3.13 -B EA/Tests/run_offline_checks.py
Requires Backend/requirements-auth-test.txt, g++, and Python 3.13.
No dependency installation or network call is made by this script. Browser
proofs and actual MetaEditor compilation are deliberately not included.
"""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "EA" / "Tests"
ENV = dict(os.environ)
ENV["PYTHONPATH"] = str(ROOT / "Backend")


def run(*args):
    print("\nVERIFY:", " ".join(map(str, args)), flush=True)
    subprocess.run([sys.executable, "-B", *map(str, args)], cwd=ROOT,
                   env=ENV, check=True, timeout=180)


def main():
    suites = 0
    for directory in sorted(TESTS.glob("Offline*")):
        # The two portable C++ directories are script checkers, NOT unittest
        # suites. Python 3.13 returns exit 5 for zero discovered tests; run the
        # actual check scripts below rather than mistaking empty discovery for
        # either a green suite or a product failure.
        if directory.is_dir() and any(directory.glob("test*.py")):
            run("-m", "unittest", "discover", "-s", directory, "-q")
            suites += 1
    # Keep the reconciled compile-only scaffold guarded on every full run.
    run("-m", "unittest", "discover", "-s", TESTS / "Stage2Foundation", "-q")
    for relative in (
        "OfflineSymbolMapping/check_offline_mapping.py",
        "OfflineSymbolMapping/check_offline_mapping_v2.py",
        "OfflineNoSendSafety/check_offline_no_send.py",
        "Stage2AccountDetector/check_account_detector.py",
        "Stage2InstrumentManager/check_instrument_manager.py",
        "Stage2Foundation/check_native_sources.py",
        "Stage2QuoteIngress/check_quote_ingress.py",
        "Stage2CheckpointCodec/check_checkpoint_codec.py",
        "Stage2CheckpointStore/check_checkpoint_store.py",
        "Stage2IntentLifecycle/check_intent_lifecycle.py",
        "Stage2LifecycleSnapshot/check_lifecycle_snapshot.py",
        "Stage2DurableLifecycle/check_durable_lifecycle.py",
        "Stage2DurableAudit/check_durable_audit.py",
        "Stage2AuditHistory/check_audit_history.py",
        "Stage2RecoveryOwner/check_recovery_owner.py",
        "Stage2RecoveryOwner/check_proof_lifecycle.py",
        "Stage2RecoveryOwner/check_archive_segments.py",
        "Stage2RecoveryOwner/check_backup_export.py",
        "Stage2RecoveryOwner/check_protection_review.py",
        "Stage2RecoveryOwner/check_account_safety.py",
        "Stage2DailySafety/check_daily_safety.py",
        "Stage2RecoveryOwner/check_daily_owner.py",
        "Stage2RecoveryOwner/check_management_cycle.py",
        "Stage2RecoveryOwner/check_feed_cycle.py",
        "Stage2RecoveryOwner/check_market_features.py",
        "Stage2RecoveryOwner/check_entry_gate.py",
        "Stage2RecoveryOwner/check_multiframe_context.py",
        "Stage2RecoveryOwner/check_execution_health.py",
        "Stage2RecoveryOwner/check_advisory_cycle.py",
        "Stage2RecoveryOwner/check_strategy_regime.py",
        "Stage2RecoveryOwner/check_position_manager.py",
        "Stage2RecoveryOwner/check_dynamic_sizer.py",
        "Stage2RecoveryOwner/check_trading_engine.py",
        "Stage2RecoveryOwner/check_operational_runtime.py",
        "Stage2RecoveryOwner/check_bridge_protocol.py",
        "IntegratedPaper/check_integrated_paper.py",
        "IntegratedPaper/check_native_decisions.py",
        "IntegratedPaper/check_native_execution.py",
        "IntegratedPaper/check_native_day.py",
    ):
        run(TESTS / relative)
    run(ROOT / "Backend/tests/check_paper_workspace_mutations.py")
    run(ROOT / "Backend/tests/check_paper_access_mutations.py")
    run(ROOT / "Backend/tests/check_paper_storage_mutations.py")
    run("-m", "pytest", "Backend", "-q")
    print(f"\nOFFLINE_VERIFY PASS: {suites} offline unittest suites, foundation static suite, 42 script checks, Backend pytest.")
    print("Synthetic/portable evidence ONLY. Not MetaEditor, broker or browser verification.")


if __name__ == "__main__":
    main()
