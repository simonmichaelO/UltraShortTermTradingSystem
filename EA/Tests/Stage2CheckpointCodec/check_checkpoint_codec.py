"""Portable exact-source checkpoint-codec checks. NOT MetaEditor or file I/O.

Requires g++ on a host with 64-bit C++ long. Static guards run before host
compilation; the compile-only foundation scaffold is never compiled or run.
"""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import zlib

HERE = Path(__file__).resolve().parent
TESTS = HERE.parent
EA = TESTS.parent
sys.path.insert(0, str(TESTS / "Stage2Foundation"))
import check_native_sources as native

HEADER = EA / "Include/USTS/Recovery/UstsCheckpointCodec.mqh"
PROBE = HERE / "UstsCheckpointCodecCheck.mq5"
RECOVERY_INCLUDE = r"#include <USTS\Recovery\UstsRecoveryState.mqh>"
CODEC_INCLUDE = r"#include <USTS\Recovery\UstsCheckpointCodec.mqh>"
DESCRIPTION = '#property description "Tickframe checkpoint codec synthetic fixtures; compile only, never execute in MT5."'
GUARD = ["#ifndef USTS_S2_CHECKPOINT_CODEC_MQH", "#define USTS_S2_CHECKPOINT_CODEC_MQH",
         "#define USTS_S2_CHECKPOINT_TEXT_MAX 256", "#define USTS_S2_CHECKPOINT_SCOPE_MAX 64",
         "#define USTS_S2_CHECKPOINT_LONG_MAX 9223372036854775807", RECOVERY_INCLUDE, "#endif"]
CALLS = native.CASES["recovery"]["calls"] | {
    "UstsS2CheckpointScopeValid", "UstsS2CheckpointShapeValid", "UstsS2CheckpointChecksum",
    "UstsS2ReadCheckpointNumber", "UstsS2ReadCheckpointToken", "UstsS2EncodeCheckpoint",
    "UstsS2DecodeCheckpoint", "StringLen", "StringGetCharacter", "StringSubstr", "IntegerToString",
    "UstsS2CExpect", "UstsS2CFixture", "UstsS2CSeal", "UstsS2CReject", "for", "while",
}
MUTATIONS = [
    ("skip checksum comparison", "if(supplied_checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)))", "if(false)"),
    ("accept padded numbers", "if(n > 1 && StringGetCharacter(text, 0) == 48)", "if(false)"),
    ("keep stale decode output", "UstsS2InitCheckpoint(c);\n   int n =", "int n ="),
    ("lose target flag", 'candidate.target_latched = (tokens[7] == "1");', 'candidate.target_latched = false;'),
    ("lose drawdown flag", 'candidate.drawdown_latched = (tokens[8] == "1");', 'candidate.drawdown_latched = false;'),
    ("allow real environment", '(c.environment == "demo" || c.environment == "paper")', 'true'),
    ("allow lower peak", "c.peak_cents >= c.day_start_cents", "c.peak_cents >= 1"),
    ("accept unknown schema", 'if(tokens[0] != "TFCP1")', 'if(false)'),
]


def load():
    # Reuse the existing exact guard for the dependency, not an unchecked include.
    native.combine(native.CASES["recovery"])
    recovery = (EA / "Include/USTS/Recovery/UstsRecoveryState.mqh").read_text()
    header = HEADER.read_text()
    probe = PROBE.read_text()
    native.check_source(header, GUARD, CALLS)
    native.check_source(probe, [DESCRIPTION, CODEC_INCLUDE], CALLS)
    for prefix in ("TFCP1|fixture-account|demo|7|100|10000|15000|0|0|",
                   "TFCP1|a|paper|1|1|1|1|1|1|"):
        vector = prefix + str(zlib.adler32(prefix.encode("ascii"))) + "\n"
        if json.dumps(vector) not in probe:
            raise AssertionError("Independent zlib golden vector absent or changed")
    if header.count(RECOVERY_INCLUDE) != 1 or probe.count(CODEC_INCLUDE) != 1:
        raise AssertionError("Include is not unique")
    header = header.replace(RECOVERY_INCLUDE, recovery, 1)
    combined = probe.replace(DESCRIPTION + "\n", "", 1).replace(CODEC_INCLUDE, header, 1)
    shim = native.CPP_SHIM + '\nstring IntegerToString(const long value) { return std::to_string(value); }\n'
    return shim + combined + "\nint main() { OnStart(); }\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    source = load()
    with TemporaryDirectory(prefix="tickframe-codec-") as temp:
        output = native.run_cpp(source, args.cxx, Path(temp), "checkpoint codec")
        expected = "CHECKPOINT_CODEC_MQ5 251 checked; 0 failed"
        if output != expected:
            raise AssertionError(f"Expected {expected!r}, got {output!r}")
        print(f"Portable exact-source C++ shim (NOT MetaEditor): {output}")
        for label, old, new in MUTATIONS:
            if source.count(old) != 1:
                raise AssertionError(f"{label}: mutation anchor not unique")
            output = native.run_cpp(source.replace(old, new, 1), args.cxx, Path(temp), label)
            if "FAILED " not in output or re.search(r"; 0 failed$", output):
                raise AssertionError(f"{label}: mutation survived")
    print(f"CHECKPOINT_CODEC mutations caught {len(MUTATIONS)}/{len(MUTATIONS)}; independent zlib vectors 2/2")


if __name__ == "__main__":
    main()
