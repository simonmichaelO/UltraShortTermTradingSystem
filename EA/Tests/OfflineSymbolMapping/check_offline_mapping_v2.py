"""Check and flatten the ten-symbol fixtures; never run MetaEditor or MT5."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_offline_mapping import (
    CPP_SHIM, HEADER_DIRECTIVES, HERE, INCLUDE as BASE_INCLUDE, MODULE as BASE_MODULE,
    PURE, check_source,
)


MODULE = BASE_MODULE.with_name("OfflineSymbolMapV2.mqh")
PROBE = HERE / "OfflineSymbolMapCheckV2.mq5"
INCLUDE = r"#include <USTS\Instruments\OfflineSymbolMapV2.mqh>"
DESCRIPTION = '#property description "Tickframe v0.2 ten-symbol mapping; synthetic fixtures only."'
EXPECTED = "OFFLINE_SYMBOL_MAP_V2 59 checked; 0 failed"
GUARD = ["#ifndef USTS_OFFLINE_SYMBOL_MAP_V2_MQH", "#define USTS_OFFLINE_SYMBOL_MAP_V2_MQH"]
COUNT = "#define USTS_OFFLINE_V2_INSTRUMENT_COUNT 10"
PURE_V2 = {
    "UstsOfflineExact", "UstsOfflineCanonical", "UstsOfflineAliasValid", "UstsOfflineScopeValid",
    "UstsOfflineOutcome", "UstsOfflineV2Canonical", "UstsOfflineV2BindingsValid", "UstsResolveOfflineSymbolV2",
    "if", "for", "return",
}
FIXTURE_V2 = {
    "OnStart", "Print", "UstsV2FixtureRow", "UstsV2FixtureLoad", "UstsV2FixtureExpect",
    "UstsV2FixtureReject", "UstsV2FixtureMatches", "UstsV2FixtureProfileChecks", "UstsV2FixtureCatalogChecks",
}


def inline_include(text: str, directive: str, content: str) -> str:
    line = directive + "\n"
    if text.count(line) != 1:
        raise SystemExit(f"Expected exactly one include line: {directive}")
    return text.replace(line, content.rstrip() + "\n", 1)


def load_source() -> str:
    base = BASE_MODULE.read_text(encoding="ascii")
    module = MODULE.read_text(encoding="ascii")
    probe = PROBE.read_text(encoding="ascii")
    check_source(base, HEADER_DIRECTIVES, PURE)
    check_source(module, [*GUARD, BASE_INCLUDE, COUNT, "#endif"], PURE_V2)
    check_source(probe, [DESCRIPTION, INCLUDE], PURE_V2 | FIXTURE_V2)
    combined = inline_include(probe, INCLUDE, inline_include(module, BASE_INCLUDE, base))
    check_source(combined, [DESCRIPTION, *GUARD, *HEADER_DIRECTIVES, COUNT, "#endif"], PURE | PURE_V2 | FIXTURE_V2)
    return combined


def run_portable_check(combined: str, cxx: str) -> None:
    # Strip only the MetaEditor property, not any resolver or fixture code.
    if not combined.startswith(DESCRIPTION + "\n"):
        raise SystemExit("Expected the description property to be first")
    cpp = CPP_SHIM + combined[len(DESCRIPTION) + 1:] + "\nint main() { OnStart(); }\n"
    with TemporaryDirectory(prefix="tickframe-offline-map-v2-") as temp:
        source = Path(temp) / "check.cpp"
        executable = Path(temp) / "check"
        source.write_text(cpp, encoding="ascii")
        subprocess.run(
            [cxx, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
             "-fsanitize=undefined", "-fno-sanitize-recover=undefined", str(source), "-o", str(executable)],
            check=True, timeout=45,
        )
        result = subprocess.run([str(executable)], check=True, text=True, capture_output=True, timeout=10)
        if result.stdout.strip() != EXPECTED or result.stderr:
            raise SystemExit(f"Unexpected v0.2 fixture result:\n{result.stdout}{result.stderr}")
        print(f"Arena portable C++ check: {result.stdout.strip()} (not a MetaEditor compile/run).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="g++", help="local C++17 compiler (default: g++)")
    parser.add_argument("--handoff", type=Path, help="write one new standalone .mq5 source after the checks")
    args = parser.parse_args()
    if args.handoff is not None and args.handoff.suffix.lower() != ".mq5":
        parser.error("handoff path must end in .mq5")
    combined = load_source()
    print("v0.2 source guard passed: local fixture logic only; all includes inlined.")
    run_portable_check(combined, args.cxx)
    if args.handoff is not None:
        payload = combined.encode("ascii")
        args.handoff.parent.mkdir(parents=True, exist_ok=True)
        with args.handoff.open("xb") as output:
            output.write(payload)
        print(f"Compile-only source: {args.handoff}")
        print(f"SHA-256: {sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
