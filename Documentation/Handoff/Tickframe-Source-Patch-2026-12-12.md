# Tickframe source patch — 2026-12-12

This is the ZIP-free, text-based equivalent of the small source delta prepared for the Tickframe handoff. It is intended for an AI coding agent that already has the Tickframe repository open. It is **not** a full project export.

## Safety and application instructions

1. Inspect the current workspace and Git status first. Preserve newer work.
2. Compare each target path below with the current workspace before applying anything.
3. Create the three new files at their exact paths if they do not already exist. If a file already exists, compare and merge; do not overwrite blindly.
4. For the two existing documentation files, append only the supplied handoff sections if they are not already present. Do not replace either entire document.
5. Keep the MQL5 scaffold non-runnable. It intentionally returns `INIT_FAILED`; do not add broker access, quote collection, order APIs, position mutation, timers or network calls.
6. The source guard is static text verification only. It is not MetaEditor compilation, terminal execution or broker verification.
7. Do not run broker-facing tests, demo orders, live orders, deployment or hosting purchases. Preserve all existing operator gates.
8. Re-run the five source-guard tests after applying, and report actual results.

## Source snapshot identity

- Original ZIP: `UltraShortTermTradingSystem-main.zip`
- Original ZIP SHA-256: `4e791f4dcfa94806681ed44fa8a5ab5a7df96f28ecf0c5fce3e84e869e059289`
- Source checkpoint identifier: `d3d097ff3cf6b9ee3d7419a85c4528df39f1477d`
- This patch contains only the handoff additions and documentation append sections; it is not a replacement for the full repository.

## New file: `EA/Experts/TickframeFoundation.mq5`

```mql5
#property strict
#property version   "0.1.0"
#property description "Tickframe Stage 2 compile-only foundation; intentionally cannot run."

// IMPORTANT PROJECT GATE:
// This file is a compile-only scaffold. It is not the trading EA.
// Stage 1 operator evidence T0-T2 must be completed before the T7 MetaEditor
// compile task is issued. Never attach or execute this file.
//
// This scaffold intentionally contains no terminal/account/symbol/quote reads,
// no network calls, no order APIs, no position modifications and no timer.
// OnInit returns INIT_FAILED so an accidental attach cannot start an EA instance.

int OnInit()
  {
   Print("Tickframe compile-only foundation: execution disabled; do not attach.");
   return(INIT_FAILED);
  }

void OnDeinit(const int reason)
  {
   // No runtime state exists in this compile-only scaffold.
  }

void OnTick()
  {
  }

```

## New file: `EA/Tests/Stage2Foundation/README.md`

```markdown
# Stage 2 compile-only source guard

`EA/Experts/TickframeFoundation.mq5` is a deliberately non-runnable MQL5 scaffold.
Its `OnInit` returns `INIT_FAILED`; its tick handler is empty; it contains no account,
symbol, quote, network, order or position-mutation calls.

The Python test checks only source text. It is **not** a MetaEditor compile, terminal
execution, broker test or proof of an operational EA.

The project's `OperatorEvidenceTasks.md` controls T7. Do not compile this file until
T0-T2 have been completed and T7 is issued. Never attach or execute the resulting
`.ex5`. Do not add order APIs to this scaffold as a shortcut around Stage 1 or Stage 5.

```

## New file: `EA/Tests/Stage2Foundation/test_compile_only_source.py`

```python
"""Static guard for the compile-only MQL5 scaffold; not a MetaEditor test."""
from pathlib import Path
import re
import unittest

SOURCE = Path(__file__).resolve().parents[2] / "Experts" / "TickframeFoundation.mq5"


class CompileOnlyFoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_source_exists_and_declares_strict_mql5(self):
        self.assertIn('#property strict', self.source)
        self.assertIn('int OnInit()', self.source)

    def test_init_refuses_to_load(self):
        init = re.search(r"int\s+OnInit\s*\(\s*\)\s*\{(.*?)\n\s*\}", self.source, re.S)
        self.assertIsNotNone(init)
        self.assertIn("return(INIT_FAILED);", init.group(1))

    def test_no_order_or_position_mutation_apis(self):
        forbidden = (
            r"\bCTrade\b", r"\bOrderSend\s*\(", r"\bOrderSendAsync\s*\(",
            r"\bPositionOpen\s*\(", r"\bPositionClose\s*\(",
            r"\bPositionModify\s*\(", r"\bOrderDelete\s*\(",
            r"\bOrderModify\s*\(", r"\bTRADE_ACTION_",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.source))

    def test_no_terminal_account_quote_or_network_collection(self):
        forbidden = (
            r"\bAccountInfo", r"\bAccountInfoInteger", r"\bAccountInfoDouble",
            r"\bSymbolInfo", r"\bCopyTicks", r"\bCopyRates", r"\bWebRequest\s*\(",
            r"\bPositionsTotal\s*\(", r"\bHistorySelect\s*\(",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.source))

    def test_tick_handler_is_empty(self):
        tick = re.search(r"void\s+OnTick\s*\(\s*\)\s*\{(.*?)\n\s*\}", self.source, re.S)
        self.assertIsNotNone(tick)
        self.assertFalse(tick.group(1).strip())


if __name__ == "__main__":
    unittest.main()

```

## Append to `EA/README.md`

Append the following section at the end of the existing file only if it is not already present:

```markdown
## Compile-only foundation handoff

`Experts/TickframeFoundation.mq5` is a minimal Stage 2 compile-only scaffold prepared in the 2026-12-12 sandbox handoff. It intentionally refuses to load (`INIT_FAILED`) and contains no broker/account reads, quote collection, network requests, order sending or position changes. It is not a runnable EA.

Its Python static guard is in `Tests/Stage2Foundation/`. That guard is not a MetaEditor compile. Follow `Documentation/Installation/OperatorEvidenceTasks.md`: T0-T2 must land before T7 is issued. Never attach or execute the compiled `.ex5`.
```

## Append to `Documentation/Decisions/ProjectRecord.md`

Append the following section at the end of the existing file only if it is not already present:

```markdown
## Sandbox handoff preparation · 2026-12-12

The owner asked for the existing ZIP snapshot to be advanced in a separate working copy and packaged for reconciliation into the premium-AI workspace. A minimal Stage 2 compile-only MQL5 scaffold was added at `EA/Experts/TickframeFoundation.mq5`. It deliberately returns `INIT_FAILED`, has an empty tick handler, and contains no account, symbol, quote, network, order or position-mutation calls. A Python source guard checks those constraints in `EA/Tests/Stage2Foundation/`; this is static source verification only.

This addition does **not** pass Stage 1, unlock T7, establish a MetaEditor compile, create a runnable EA, or change any broker/collection/order permission. T0-T2 and the documented T7 gate remain in force. No existing offline fixture, release, archive, source backup or broker evidence was modified. This is a handoff-preparation change in the extracted sandbox copy, not a release or remote repository update.
```

## Verification boundary

The patch adds only a deliberately non-runnable MQL5 scaffold, a Python static source guard and documentation. It does not implement the production trading EA, a broker connection, order execution, live dashboard controls or deployment. Do not report the project as complete. The separate build audit report provides the wider offline test results and limitations.
