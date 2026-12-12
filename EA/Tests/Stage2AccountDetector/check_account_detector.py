"""Portable check for EA/Include/USTS/Data/UstsAccountDetector.mqh.

Mirrors the header's decision table in Python over synthetic account facts and
verifies the MQL5 source structurally: include guard, no sending, no terminal,
network, file or trade-class dependency, and the fixed refusal order. Runs
without MetaEditor; the native compile check is T7 and stays operator-gated.

Usage: python3 check_account_detector.py   ->  "ACCOUNT_DETECTOR_S2 N checked; 0 failed"
Exit code 0 only when every check passes.
"""

from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
HEADER = HERE.parents[1] / "Include" / "USTS" / "Data" / "UstsAccountDetector.mqh"

UNKNOWN = -1
TRADE_DEMO, TRADE_CONTEST, TRADE_REAL = 0, 1, 2
MARGIN_NETTING, MARGIN_EXCHANGE, MARGIN_HEDGING = 0, 1, 2

APPROVED = "approved"
INCOMPLETE = "facts_incomplete"
MARGIN_REFUSED = "margin_mode_refused"
TRADE_REFUSED = "trade_mode_refused"
OPPOSITE_REFUSED = "opposite_not_permitted"
FIGURES_REFUSED = "figures_refused"

MAX_LEVERAGE = 3000

CHECKS = 0
FAILURES = []


def check(name, ok):
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILURES.append(name)


# ---- Python mirror of UstsS2ClassifyAccount (same fixed order) -------------

def classify(f):
    trade, margin, opposite = f["trade_mode"], f["margin_mode"], f["opposite_allowed"]
    if trade == UNKNOWN or margin == UNKNOWN or opposite == UNKNOWN:
        return INCOMPLETE
    if trade not in (TRADE_DEMO, TRADE_CONTEST, TRADE_REAL):
        return INCOMPLETE
    if margin not in (MARGIN_NETTING, MARGIN_EXCHANGE, MARGIN_HEDGING):
        return INCOMPLETE
    if opposite not in (0, 1):
        return INCOMPLETE
    if margin != MARGIN_HEDGING:
        return MARGIN_REFUSED
    if trade != TRADE_DEMO:
        return TRADE_REFUSED
    if opposite != 1:
        return OPPOSITE_REFUSED
    if not (1 <= f["leverage"] <= MAX_LEVERAGE):
        return FIGURES_REFUSED
    if f["balance_cents"] < 0 or f["equity_cents"] < 0 or f["free_margin_cents"] < 0:
        return FIGURES_REFUSED
    if f["free_margin_cents"] > f["equity_cents"]:
        return FIGURES_REFUSED
    return APPROVED


def facts(**over):
    base = dict(trade_mode=TRADE_DEMO, margin_mode=MARGIN_HEDGING, opposite_allowed=1,
                leverage=500, balance_cents=1_000_00, equity_cents=1_000_00,
                free_margin_cents=99_00, currency="USD", currency_observed=True)
    base.update(over)
    return base


def expect(name, f, want):
    check(name, classify(f) == want)


# ---- decision-table cases ---------------------------------------------------

# approved path and its edges
expect("approved baseline", facts(), APPROVED)
expect("approved leverage 1", facts(leverage=1), APPROVED)
expect("approved leverage max", facts(leverage=MAX_LEVERAGE), APPROVED)
expect("approved equity above balance", facts(equity_cents=2_000_00, free_margin_cents=1_990_00), APPROVED)
expect("approved zero equity", facts(balance_cents=0, equity_cents=0, free_margin_cents=0), APPROVED)
expect("approved free margin equals equity", facts(free_margin_cents=1_000_00), APPROVED)
expect("approved currency unobserved still approved but flagged",
       facts(currency_observed=False), APPROVED)

# 1 facts incomplete: every unknown field blocks, in the documented order
expect("unknown trade mode", facts(trade_mode=UNKNOWN), INCOMPLETE)
expect("unknown margin mode", facts(margin_mode=UNKNOWN), INCOMPLETE)
expect("unknown opposite permission", facts(opposite_allowed=UNKNOWN), INCOMPLETE)
expect("all unknown", facts(trade_mode=UNKNOWN, margin_mode=UNKNOWN, opposite_allowed=UNKNOWN), INCOMPLETE)
expect("out-of-range trade mode", facts(trade_mode=7), INCOMPLETE)
expect("negative trade mode below unknown", facts(trade_mode=-9), INCOMPLETE)
expect("out-of-range margin mode", facts(margin_mode=9), INCOMPLETE)
expect("out-of-range opposite flag", facts(opposite_allowed=2), INCOMPLETE)
expect("unknown beats a bad margin mode (order 1 before 2)",
       facts(trade_mode=UNKNOWN, margin_mode=MARGIN_NETTING), INCOMPLETE)

# 2 margin mode refusals
expect("netting refused", facts(margin_mode=MARGIN_NETTING), MARGIN_REFUSED)
expect("exchange refused", facts(margin_mode=MARGIN_EXCHANGE), MARGIN_REFUSED)
expect("netting with opposite permission still refused",
       facts(margin_mode=MARGIN_NETTING, opposite_allowed=1), MARGIN_REFUSED)

# 3 trade mode refusals (only after margin mode passes)
expect("real money refused", facts(trade_mode=TRADE_REAL), TRADE_REFUSED)
expect("contest refused", facts(trade_mode=TRADE_CONTEST), TRADE_REFUSED)
expect("real money on netting is refused as margin first (order 2 before 3)",
       facts(trade_mode=TRADE_REAL, margin_mode=MARGIN_NETTING), MARGIN_REFUSED)

# 4 opposite-position permission (only after demo+hedging)
expect("hedging without opposite permission refused", facts(opposite_allowed=0), OPPOSITE_REFUSED)
expect("opposite refusal loses to real-money refusal (order 3 before 4)",
       facts(trade_mode=TRADE_REAL, opposite_allowed=0), TRADE_REFUSED)

# 5 figures
expect("leverage zero refused", facts(leverage=0), FIGURES_REFUSED)
expect("leverage negative refused", facts(leverage=-1), FIGURES_REFUSED)
expect("leverage above max refused", facts(leverage=MAX_LEVERAGE + 1), FIGURES_REFUSED)
expect("negative balance refused", facts(balance_cents=-1), FIGURES_REFUSED)
expect("negative equity refused", facts(equity_cents=-1), FIGURES_REFUSED)
expect("negative free margin refused", facts(free_margin_cents=-1), FIGURES_REFUSED)
expect("free margin above equity refused", facts(free_margin_cents=1_000_01), FIGURES_REFUSED)
expect("figures refused only after approvals 1-4 (real+bad figures is trade refusal)",
       facts(trade_mode=TRADE_REAL, leverage=0), TRADE_REFUSED)
expect("opposite-refused beats bad figures (order 4 before 5)",
       facts(opposite_allowed=0, leverage=0), OPPOSITE_REFUSED)

# ---- structural source checks ----------------------------------------------

src = HEADER.read_text()

check("header exists", HEADER.exists())
check("include guard ifndef", "#ifndef USTS_S2_ACCOUNT_DETECTOR_MQH" in src)
check("include guard define", "#define USTS_S2_ACCOUNT_DETECTOR_MQH" in src)
check("include guard endif", "#endif // USTS_S2_ACCOUNT_DETECTOR_MQH" in src)

BANNED = [
    "OrderSend", "OrderCalcMargin", "PositionOpen", "PositionClose", "PositionModify",
    "CTrade", "Trade\\.", "WebRequest", "SocketCreate", "FileOpen", "FileWrite",
    "TerminalInfo", "AccountInfo", "SymbolInfo", "MarketBook", "CopyRates", "CopyTicks",
    "TimeCurrent", "TimeTradeServer", "Alert", "SendNotification", "SendMail", "SendFTP",
    "#import",
]
for token in BANNED:
    # comments may name terminal functions in prose; only code lines count
    code_hits = [ln for ln in src.splitlines()
                 if re.search(token, ln) and not ln.strip().startswith("//")]
    check(f"no {token!r} in code", not code_hits)

REQUIRED = [
    "USTS_S2_MODE_UNKNOWN      (-1)",
    "#define USTS_S2_TRADE_DEMO        0",
    "#define USTS_S2_TRADE_REAL        2",
    "#define USTS_S2_MARGIN_RETAIL_HEDGING   2",
    "#define USTS_S2_MAX_LEVERAGE      3000",
    "ENUM_USTS_S2_ACCOUNT_VERDICT UstsS2ClassifyAccount(const UstsS2AccountFacts &f",
    "v.hedging_with_opposite = true;",
]
for needle in REQUIRED:
    check(f"source contains {needle[:48]!r}", needle in src)

# refusal order in code: the return sites must appear in the documented order
order = [
    "USTS_S2_FACTS_INCOMPLETE;",
    "USTS_S2_MARGIN_MODE_REFUSED;",
    "USTS_S2_TRADE_MODE_REFUSED;",
    "USTS_S2_OPPOSITE_NOT_PERMITTED;",
    "USTS_S2_FIGURES_REFUSED;",
    "USTS_S2_ACCOUNT_APPROVED;",
]
positions = []
for needle in order:
    hits = [m.start() for m in re.finditer(r"v\.verdict\s*=\s*" + re.escape(needle), src)]
    check(f"verdict assigned: {needle}", bool(hits))
    positions.append(min(hits) if hits else -1)
check("refusal order is 1..5 then approved", positions == sorted(positions) and -1 not in positions)

# the three mandatory-unknown fields are each tested before anything else
facts_block = src.split("// 2. Margin mode")[0]
for field in ("f.trade_mode == USTS_S2_MODE_UNKNOWN",
              "f.margin_mode == USTS_S2_MODE_UNKNOWN",
              "f.opposite_allowed == USTS_S2_MODE_UNKNOWN"):
    check(f"unknown test present: {field}", field in facts_block)

# ---- compile-probe structural checks (UstsAccountDetectorCheck.mq5) --------

PROBE = HERE / "UstsAccountDetectorCheck.mq5"
probe = PROBE.read_text() if PROBE.exists() else ""

check("probe exists", PROBE.exists())
check("probe includes the header",
      "#include <USTS\\Data\\UstsAccountDetector.mqh>" in probe)
check("probe has OnStart", "void OnStart()" in probe)
check("probe prints the summary tag",
      'Print("ACCOUNT_DETECTOR_MQ5 ", g_checked, " checked; ", g_failed, " failed");' in probe)
expect_calls = len(re.findall(r"UstsS2Expect\(", probe)) - 1  # minus the helper definition
check("probe carries 24 mirrored cases", expect_calls == 24)
PROBE_BANNED = ["OrderSend", "CTrade", "WebRequest", "FileOpen", "FileWrite",
                "AccountInfo", "TerminalInfo", "SymbolInfo", "SendNotification", "#import"]
for token in PROBE_BANNED:
    code_hits = [ln for ln in probe.splitlines()
                 if token in ln and not ln.strip().startswith("//")]
    check(f"probe has no {token!r} in code", not code_hits)
probe_case_names = set(re.findall(r'UstsS2Expect\("([^"]+)"', probe))
check("probe case names unique", len(probe_case_names) == 24)

# ---- verdict ---------------------------------------------------------------

if FAILURES:
    for name in FAILURES:
        print("FAILED:", name)
    print(f"ACCOUNT_DETECTOR_S2 {CHECKS} checked; {len(FAILURES)} failed")
    sys.exit(1)
print(f"ACCOUNT_DETECTOR_S2 {CHECKS} checked; 0 failed")
