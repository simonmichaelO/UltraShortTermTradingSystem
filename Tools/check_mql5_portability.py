#!/usr/bin/env python3
"""Static MetaEditor MQL5 portability & safety audit for new Milestone 1-2 EA files."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EA_FILES = [
    ROOT / "EA/Experts/TickframeDemo.mq5",
    ROOT / "EA/Include/USTS/Execution/UstsExecutionAdapter.mqh",
    ROOT / "EA/Include/USTS/Integration/UstsOperationalRuntime.mqh",
    ROOT / "EA/Include/USTS/Integration/UstsBridgeProtocol.mqh",
]

FORBIDDEN_CPP_ONLY = ("std::", "nullptr", "#include <iostream>", "#include <vector>", "template<")


def main() -> int:
    for path in EA_FILES:
        raw = path.read_bytes()
        try:
            text = raw.decode("ascii")
        except UnicodeDecodeError as exc:
            raise AssertionError(f"Non-ASCII byte in {path}: {exc}") from exc
        assert text.count("{") == text.count("}"), f"Unbalanced braces in {path}"
        assert text.count("(") == text.count(")"), f"Unbalanced parens in {path}"
        assert text.count("[") == text.count("]"), f"Unbalanced brackets in {path}"
        for bad in FORBIDDEN_CPP_ONLY:
            assert bad not in text, f"C++-only token '{bad}' in MQL5 file {path}"
        if path.suffix == ".mqh":
            assert "#ifndef " in text and "#define " in text and "#endif" in text, f"Missing include guard in {path}"
        for m in re.finditer(r"#include\s+<([^>]+)>", text):
            rel = m.group(1).replace("\\", "/")
            if rel.startswith("USTS/"):
                inc_target = ROOT / "EA/Include" / rel
                assert inc_target.exists(), f"Missing USTS include {rel} referenced by {path}"
    demo_txt = (ROOT / "EA/Experts/TickframeDemo.mq5").read_text(encoding="ascii")
    for req in ("ACCOUNT_TRADE_MODE_DEMO", "ACCOUNT_MARGIN_MODE_RETAIL_HEDGING", "overall_shutdown"):
        assert req in demo_txt, f"Missing required safety check '{req}' in TickframeDemo.mq5"
    print(f"MQL5_PORTABILITY PASS: {len(EA_FILES)} files ASCII-clean, includes resolved, zero C++-only leaks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
