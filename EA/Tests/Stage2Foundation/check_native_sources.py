"""Run exact S2 headers and fixture probes through a small portable C++ shim.

Not MetaEditor evidence. No terminal access. Requires g++ or --cxx. Refuses
unexpected directives, runtime inputs, and function calls before compiling.
Mutation checks prove several safety assertions actually fail when broken.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

TESTS = Path(__file__).resolve().parents[1]
EA = TESTS.parent
sys.path.insert(0, str(TESTS / "OfflineSymbolMapping"))
from check_offline_mapping import CPP_SHIM, check_source

CASES = {
    "account": {
        "header": "Data/UstsAccountDetector.mqh",
        "probe": "Stage2AccountDetector/UstsAccountDetectorCheck.mq5",
        "guard": "USTS_S2_ACCOUNT_DETECTOR_MQH",
        "calls": {"USTS_S2_MODE_UNKNOWN", "UstsS2InitFacts", "UstsS2InitVerdict", "UstsS2ClassifyAccount",
                  "UstsS2Expect", "UstsS2DemoHedging", "OnStart", "Print", "if", "return"},
        "expected": "ACCOUNT_DETECTOR_MQ5 24 checked; 0 failed",
        "mutations": [
            ("refuse demo", "f.trade_mode != USTS_S2_TRADE_DEMO)",
             "f.trade_mode == USTS_S2_TRADE_DEMO)"),
            ("accept real", "if(f.trade_mode != USTS_S2_TRADE_DEMO)", "if(false)"),
            ("skip figure gate", "f.leverage < 1 || f.leverage > USTS_S2_MAX_LEVERAGE", "false"),
        ],
    },
    "instruments": {
        "header": "Instruments/UstsInstrumentManager.mqh",
        "probe": "Stage2InstrumentManager/UstsInstrumentManagerCheck.mq5",
        "guard": "USTS_S2_INSTRUMENT_MANAGER_MQH",
        "calls": {"UstsS2CanonicalName", "UstsS2CanonicalIndex", "UstsS2InitInstrumentBook",
                  "UstsS2RecordMapping", "UstsS2RecordMissing", "UstsS2SelectActive",
                  "UstsS2ClearActive", "UstsS2MayEnter", "UstsS2MayManage", "UstsS2IExpect",
                  "StringLen", "OnStart", "Print", "if", "for", "switch", "return"},
        "expected": "INSTRUMENT_MANAGER_MQ5 98 checked; 0 failed",
        "mutations": [
            ("allow entries on old selection", "if(b.active_index != index)", "if(false)"),
            ("stop deselected management", "return(true);\n  }\n\n#endif",
             "return(b.active_index == index);\n  }\n\n#endif"),
            ("allow rebinding", "&& b.rows[index].broker_symbol != broker_symbol)",
             "&& false)"),
        ],
    },
    "ticks": {
        "header": "Data/UstsTickPipeline.mqh",
        "probe": "Stage2TickPipeline/UstsTickPipelineCheck.mq5",
        "guard": "USTS_S2_TICK_PIPELINE_MQH",
        "calls": {"UstsS2InitQuoteBucket", "UstsS2InitTickPipeline", "UstsS2AdvanceQuoteWindow",
                  "UstsS2PushQuote", "UstsS2TExpect", "OnStart", "Print", "if", "for", "return"},
        "expected": "TICK_PIPELINE_MQ5 54 checked; 0 failed",
        "mutations": [
            ("accept rollback", "if(msc < p.last_msc)", "if(false)"),
            ("shift bucket edge", "long number = msc / w.width_msc;",
             "long number = (msc - 1) / w.width_msc;"),
            ("fabricate gap count", "w.skipped_now = number - w.forming.interval_number - 1;",
             "w.skipped_now = 0;"),
        ],
    },
}


def combine(case):
    header = (EA / "Include" / "USTS" / case["header"]).read_text()
    probe = (TESTS / case["probe"]).read_text()
    guard = case["guard"]
    defines = [line.strip() for line in header.splitlines() if line.startswith("#define ")]
    # Define values are pinned, not accepted from arbitrary future source edits.
    expected_defines = {
        "USTS_S2_ACCOUNT_DETECTOR_MQH": [
            "#define USTS_S2_ACCOUNT_DETECTOR_MQH", "#define USTS_S2_MODE_UNKNOWN      (-1)",
            "#define USTS_S2_TRADE_DEMO        0", "#define USTS_S2_TRADE_CONTEST     1",
            "#define USTS_S2_TRADE_REAL        2", "#define USTS_S2_MARGIN_RETAIL_NETTING   0",
            "#define USTS_S2_MARGIN_EXCHANGE         1", "#define USTS_S2_MARGIN_RETAIL_HEDGING   2",
            "#define USTS_S2_MAX_LEVERAGE      3000", "#define USTS_S2_CURRENCY_LEN      16"],
        "USTS_S2_TICK_PIPELINE_MQH": ["#define USTS_S2_TICK_PIPELINE_MQH",
            "#define USTS_S2_TICK_COUNT_MAX 2147483647"],
        "USTS_S2_INSTRUMENT_MANAGER_MQH": ["#define USTS_S2_INSTRUMENT_MANAGER_MQH",
            "#define USTS_S2_INSTRUMENT_COUNT 10", "#define USTS_S2_SYMBOL_MAX 31"],
    }[guard]
    if defines != expected_defines:
        raise SystemExit("Header constants changed: review the test contract")
    check_source(header, [f"#ifndef {guard}", *defines, "#endif"], case["calls"])
    lines = probe.splitlines()
    description = lines[0]
    include = "#include <USTS\\" + case["header"].replace("/", "\\") + ">"
    check_source(probe, [description, include], case["calls"])
    if not description.startswith('#property description "') or lines.count(include) != 1:
        raise SystemExit("Unexpected probe preamble")
    combined = "\n".join(lines[1:]).replace(include, header, 1)
    return CPP_SHIM + combined + "\nint main() { OnStart(); }\n"


def run_cpp(source, compiler, directory, label):
    cpp = directory / "probe.cpp"
    exe = directory / "probe"
    cpp.write_text(source)
    compiled = subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic",
                    "-Wno-unused-parameter", "-fsanitize=undefined",
                    "-fno-sanitize-recover=undefined", str(cpp), "-o", str(exe)],
                   capture_output=True, text=True, timeout=45)
    if compiled.returncode:
        raise AssertionError(f"{label}: portable compilation failed:\n{compiled.stderr}")
    result = subprocess.run([str(exe)], check=True, capture_output=True, text=True, timeout=10)
    if result.stderr:
        raise AssertionError(f"{label}: unexpected stderr: {result.stderr}")
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    mutations = 0
    with TemporaryDirectory(prefix="tickframe-s2-") as temp:
        for name, case in CASES.items():
            source = combine(case)
            actual = run_cpp(source, args.cxx, Path(temp), name)
            if actual != case["expected"]:
                raise AssertionError(f"{name}: expected {case['expected']!r}, got {actual!r}")
            print(f"Portable exact-source C++ shim (NOT MetaEditor): {actual}")
            for label, old, new in case["mutations"]:
                if source.count(old) != 1:
                    raise AssertionError(f"{label}: mutation anchor not unique")
                output = run_cpp(source.replace(old, new, 1), args.cxx, Path(temp), label)
                if "FAILED " not in output or re.search(r"; 0 failed$", output):
                    raise AssertionError(f"{label}: mutation survived")
                mutations += 1
    print(f"S2_NATIVE_SOURCE mutations caught {mutations}/{mutations}")


if __name__ == "__main__":
    main()
