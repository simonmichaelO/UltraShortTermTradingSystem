"""Run the fixture logic via C++ in Arena; never claim a native MetaEditor build."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
MODULE = HERE.parents[1] / "Include" / "USTS" / "Instruments" / "OfflineSymbolMap.mqh"
PROBE = HERE / "OfflineSymbolMapCheck.mq5"
INCLUDE = r"#include <USTS\Instruments\OfflineSymbolMap.mqh>"
DESCRIPTION = '#property description "Tickframe offline symbol mapping check; synthetic fixtures only."'
EXPECTED = "OFFLINE_SYMBOL_MAP 46 checked; 0 failed"
HEADER_DIRECTIVES = [
    "#ifndef USTS_OFFLINE_SYMBOL_MAP_MQH",
    "#define USTS_OFFLINE_SYMBOL_MAP_MQH",
    "#define USTS_OFFLINE_INSTRUMENT_COUNT 8",
    "#define USTS_OFFLINE_CATALOG_CAPACITY 64",
    "#endif",
]
PURE = {
    "UstsOfflineExact", "UstsOfflineCanonical", "UstsOfflineAliasValid",
    "UstsOfflineScopeValid", "UstsOfflineBindingsValid", "UstsOfflineOutcome",
    "UstsResolveOfflineSymbol", "StringLen", "StringGetCharacter", "StringSubstr",
    "if", "for", "return",
}
FIXTURE_ONLY = {
    "OnStart", "Print", "UstsFixtureSetRow", "UstsFixtureLoad", "UstsFixtureExpect",
    "UstsFixtureReject", "UstsFixtureCheckMatches", "UstsFixtureCheckScopeAndBindings",
    "UstsFixtureCheckCatalog",
}
TOKENS = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//[^\n]*|/\*[\s\S]*?\*/''')
RUNTIME_TOKENS = re.compile(r"\b(?:input|extern|_Symbol|_Period|_Digits|_Point|_LastError|_StopFlag)\b")

# Only local string primitives and printing of the same fixtures. The resolver and
# the fixture cases below this shim are the exact MQL source, not a Python reimplementation.
CPP_SHIM = r'''
#include <iostream>
#include <string>
using string = std::string;
int StringLen(const string &s) { return static_cast<int>(s.size()); }
int StringGetCharacter(const string &s, int i) { return static_cast<unsigned char>(s.at(i)); }
string StringSubstr(const string &s, int at, int length) { return s.substr(at, length); }
template<typename... Parts> void Print(const Parts&... parts) {
    (std::cout << ... << parts) << '\n';
}
'''


def without_comments(text: str) -> str:
    return TOKENS.sub(lambda m: m[0] if m[0][0] in "\"'" else "\n" * m[0].count("\n") + " ", text)


def check_source(text: str, directives: list[str], allowed_calls: set[str]) -> None:
    uncommented = without_comments(text)
    actual_directives = [line.strip() for line in uncommented.splitlines() if line.lstrip().startswith("#")]
    if actual_directives != directives:
        raise SystemExit(f"Unexpected MQL directives: {actual_directives}")
    code = TOKENS.sub(" ", uncommented)
    calls = set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", code))
    if calls - allowed_calls or RUNTIME_TOKENS.search(code):
        raise SystemExit(f"Unexpected MQL calls or runtime inputs: {sorted(calls - allowed_calls)}")


def load_source() -> str:
    module = MODULE.read_text(encoding="ascii")
    probe = PROBE.read_text(encoding="ascii")
    check_source(module, HEADER_DIRECTIVES, PURE)
    check_source(probe, [DESCRIPTION, INCLUDE], PURE | FIXTURE_ONLY)
    include_line = INCLUDE + "\n"
    if probe.count(include_line) != 1:
        raise SystemExit("Expected exactly one include line to inline into the handoff")
    combined = probe.replace(include_line, module.rstrip() + "\n", 1)
    check_source(combined, [DESCRIPTION, *HEADER_DIRECTIVES], PURE | FIXTURE_ONLY)
    return combined


def run_portable_check(combined: str, cxx: str) -> None:
    # Only the MetaEditor property directive is removed for C++; it is kept in the handoff.
    if not combined.startswith(DESCRIPTION + "\n"):
        raise SystemExit("Expected the description property to be first")
    cpp = CPP_SHIM + combined[len(DESCRIPTION) + 1:] + "\nint main() { OnStart(); }\n"
    with TemporaryDirectory(prefix="tickframe-offline-map-") as temp:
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
            raise SystemExit(f"Unexpected fixture result:\n{result.stdout}{result.stderr}")
        print(f"Arena portable C++ check: {result.stdout.strip()} (not a MetaEditor compile/run).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="g++", help="local C++17 compiler (default: g++)")
    parser.add_argument("--handoff", type=Path, help="write a new standalone .mq5 source after the checks")
    args = parser.parse_args()
    if args.handoff is not None and args.handoff.suffix.lower() != ".mq5":
        parser.error("handoff path must end in .mq5")
    combined = load_source()
    print("Source guard passed: local fixture logic only; no external MQL includes or runtime adapters in the handoff.")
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
