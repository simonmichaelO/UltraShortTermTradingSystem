"""Verify the v0.3 synthetic logic and export one standalone MQL5 compile check."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "OfflineSymbolMapping"))
import check_offline_mapping as v1
import check_offline_mapping_v2 as v2


ROOT = HERE.parents[1] / "Include" / "USTS"
RECOVERY = ROOT / "Recovery" / "OfflineEntryReconcile.mqh"
GATE = ROOT / "Risk" / "OfflineEntryGate.mqh"
PROBE = HERE / "OfflineNoSendSafetyCheck.mq5"
RECOVERY_INCLUDE = r"#include <USTS\Recovery\OfflineEntryReconcile.mqh>"
GATE_INCLUDE = r"#include <USTS\Risk\OfflineEntryGate.mqh>"
DESCRIPTION = '#property description "Tickframe v0.3 no-send safety; synthetic compile-only checkpoint."'
EXPECTED = "OFFLINE_NO_SEND_V3 66 checked; 0 failed"
RECOVERY_GUARD = ["#ifndef USTS_OFFLINE_ENTRY_RECONCILE_MQH", "#define USTS_OFFLINE_ENTRY_RECONCILE_MQH"]
GATE_GUARD = ["#ifndef USTS_OFFLINE_ENTRY_GATE_MQH", "#define USTS_OFFLINE_ENTRY_GATE_MQH"]
RECOVERY_DEFINES = ["#define USTS_V3_LIMIT 1000000000", "#define USTS_V3_MAX_AGE 3"]
GATE_DEFINES = ["#define USTS_V3_DAY_SECONDS 86400", "#define USTS_V3_MAX_SPREAD 8"]
BOOK_CALLS = {
    "UstsV3Bounded", "UstsV3SameScope", "UstsV3InitBook", "UstsV3Off", "UstsV3LoseBook",
    "UstsV3AtCurrentProof", "UstsV3Phase", "UstsV3ReconcileMock", "UstsV3RecordMockIntent",
}
GATE_CALLS = {
    "UstsV3InitDay", "UstsV3LoseCoverage", "UstsV3ObserveMark", "UstsV3ControlVeto", "UstsV3ArmFixture",
    "UstsV3VolumeOnGrid", "UstsV3CloseFitsGrid", "UstsV3Evaluate",
}
FIXTURE_CALLS = {
    "OnStart", "Print", "UstsV3Check", "UstsV3FixtureScope", "UstsV3FixtureProof", "UstsV3FixtureMark",
    "UstsV3LoadFixture", "UstsV3FixtureGate", "UstsV3FixtureExpect", "UstsV3CheckPending",
    "UstsV3CheckWindowsAndCost", "UstsV3CheckDaily",
}


def repository_sources() -> str:
    base, mapper, recovery, gate, probe = (
        path.read_text(encoding="ascii") for path in (v1.MODULE, v2.MODULE, RECOVERY, GATE, PROBE)
    )
    check = v1.check_source
    check(base, v1.HEADER_DIRECTIVES, v1.PURE)
    check(mapper, [*v2.GUARD, v1.INCLUDE, v2.COUNT, "#endif"], v2.PURE_V2)
    check(recovery, [*RECOVERY_GUARD, v2.INCLUDE, *RECOVERY_DEFINES, "#endif"],
          BOOK_CALLS | {"if", "return", "UstsOfflineExact", "UstsOfflineScopeValid", "UstsOfflineV2Canonical"})
    check(gate, [*GATE_GUARD, RECOVERY_INCLUDE, *GATE_DEFINES, "#endif"],
          GATE_CALLS | {"if", "return", "UstsV3Bounded", "UstsV3SameScope", "UstsV3LoseBook", "UstsV3Off",
                        "UstsV3AtCurrentProof", "UstsResolveOfflineSymbolV2", "UstsOfflineExact"})
    check(probe, [DESCRIPTION, GATE_INCLUDE], FIXTURE_CALLS | BOOK_CALLS | GATE_CALLS | {"if", "for", "return"})
    mapper = v2.inline_include(mapper, v1.INCLUDE, base)
    recovery = v2.inline_include(recovery, v2.INCLUDE, mapper)
    gate = v2.inline_include(gate, RECOVERY_INCLUDE, recovery)
    combined = v2.inline_include(probe, GATE_INCLUDE, gate)
    check(combined, [DESCRIPTION, *GATE_GUARD, *RECOVERY_GUARD, *v2.GUARD, *v1.HEADER_DIRECTIVES,
                     v2.COUNT, "#endif", *RECOVERY_DEFINES, "#endif", *GATE_DEFINES, "#endif"],
          FIXTURE_CALLS | BOOK_CALLS | GATE_CALLS | v1.PURE | v2.PURE_V2)
    return combined


def run_portable(source: str, compiler: str) -> None:
    if not source.startswith(DESCRIPTION + "\n"):
        raise SystemExit("Expected the MetaEditor property at the start")
    cpp = v1.CPP_SHIM + source[len(DESCRIPTION) + 1:] + "\nint main() { OnStart(); }\n"
    with TemporaryDirectory(prefix="tickframe-nosend-") as temp:
        path = Path(temp) / "safety.cpp"
        exe = Path(temp) / "safety"
        path.write_text(cpp, encoding="ascii")
        subprocess.run([compiler, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-fsanitize=undefined", "-fno-sanitize-recover=undefined", str(path), "-o", str(exe)],
                       check=True, timeout=45)
        result = subprocess.run([str(exe)], check=True, text=True, capture_output=True, timeout=10)
    if result.stdout.strip() != EXPECTED or result.stderr:
        raise SystemExit(f"Unexpected v0.3 fixture result:\n{result.stdout}{result.stderr}")
    print(f"Arena C++ shim: {result.stdout.strip()} (not MetaEditor or MT5 execution).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--handoff", type=Path, help="Write one new standalone .mq5 after passing checks")
    args = parser.parse_args()
    if args.handoff is not None and args.handoff.suffix.lower() != ".mq5":
        parser.error("handoff path must end in .mq5")
    source = repository_sources()
    print("Source guard passed: only local fixture functions; no terminal or execution adapter.")
    run_portable(source, args.cxx)
    if args.handoff is not None:
        payload = source.encode("ascii")
        args.handoff.parent.mkdir(parents=True, exist_ok=True)
        with args.handoff.open("xb") as handle:
            handle.write(payload)
        print(f"Compile-only source: {args.handoff}")
        print(f"SHA-256: {sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
