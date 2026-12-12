"""Portable check for EA/Include/USTS/Instruments/UstsInstrumentManager.mqh.

Mirrors the instrument book's rules in Python over synthetic mapping and
selection facts, and verifies the MQL5 source structurally (guard, banned-call
scan, canonical list, refusal order). No MetaEditor needed; native compile
evidence stays operator-gated (T7).

Usage: python3 check_instrument_manager.py  ->  "INSTRUMENT_MANAGER_S2 N checked; 0 failed"
"""

from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
HEADER = HERE.parents[1] / "Include" / "USTS" / "Instruments" / "UstsInstrumentManager.mqh"

CANONICAL = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
             "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD"]
N = len(CANONICAL)
SYMBOL_MAX = 31

UNKNOWN, OBSERVED, MISSING = 0, 1, 2
OK, BAD_INDEX, EMPTY_SYMBOL, DUPLICATE, MAPPING_MISSING, MAPPING_LOCKED = range(6)

CHECKS = 0
FAILURES = []


def check(name, ok):
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILURES.append(name)


# ---- Python mirror ----------------------------------------------------------

def new_book():
    return {"rows": [{"canonical": c, "broker": "", "mapping": UNKNOWN} for c in CANONICAL],
            "active": -1, "selections": 0}


def record_mapping(b, idx, symbol):
    if not (0 <= idx < N):
        return BAD_INDEX
    if not (1 <= len(symbol) <= SYMBOL_MAX):
        return EMPTY_SYMBOL
    for i, row in enumerate(b["rows"]):
        if i != idx and row["mapping"] == OBSERVED and row["broker"] == symbol:
            return DUPLICATE
    if b["rows"][idx]["mapping"] == OBSERVED and b["rows"][idx]["broker"] != symbol:
        return MAPPING_LOCKED
    b["rows"][idx]["broker"] = symbol
    b["rows"][idx]["mapping"] = OBSERVED
    return OK


def record_missing(b, idx):
    if not (0 <= idx < N):
        return BAD_INDEX
    if b["rows"][idx]["mapping"] == OBSERVED:
        return MAPPING_LOCKED
    b["rows"][idx]["broker"] = ""
    b["rows"][idx]["mapping"] = MISSING
    return OK


def select(b, idx):
    if not (0 <= idx < N):
        return BAD_INDEX
    if b["rows"][idx]["mapping"] != OBSERVED:
        return MAPPING_MISSING
    if b["active"] == idx:
        return OK
    b["active"] = idx
    b["selections"] += 1
    return OK


def clear(b):
    b["active"] = -1


def may_enter(b, idx):
    return 0 <= idx < N and b["active"] == idx and b["rows"][idx]["mapping"] == OBSERVED


def may_manage(b, idx):
    return 0 <= idx < N


def expect(name, got, want):
    check(name, got == want)


# ---- cases ------------------------------------------------------------------

b = new_book()
expect("fresh book has no selection", b["active"], -1)
expect("fresh rows unknown", {r["mapping"] for r in b["rows"]}, {UNKNOWN})

# mapping records
expect("record EURUSD observed", record_mapping(b, 0, "EURUSD.m"), OK)
expect("exact name stored, no suffix stripping", b["rows"][0]["broker"], "EURUSD.m")
expect("record bad index", record_mapping(b, N, "X"), BAD_INDEX)
expect("record negative index", record_mapping(b, -1, "X"), BAD_INDEX)
expect("record empty symbol", record_mapping(b, 1, ""), EMPTY_SYMBOL)
expect("record over-long symbol", record_mapping(b, 1, "S" * (SYMBOL_MAX + 1)), EMPTY_SYMBOL)
expect("record max-length symbol ok", record_mapping(b, 1, "G" * SYMBOL_MAX), OK)
expect("duplicate across instruments refused", record_mapping(b, 2, "EURUSD.m"), DUPLICATE)
expect("refused duplicate changed nothing", b["rows"][2]["mapping"], UNKNOWN)
expect("re-record same instrument same symbol ok", record_mapping(b, 0, "EURUSD.m"), OK)
expect("rebind to another symbol refused", record_mapping(b, 0, "EURUSDpro"), MAPPING_LOCKED)
expect("original binding stays reserved", record_mapping(b, 2, "EURUSD.m"), DUPLICATE)

# missing records
expect("missing on unknown ok", record_missing(b, 9), OK)
expect("missing blocks selection", select(b, 9), MAPPING_MISSING)
expect("missing on observed refused", record_missing(b, 0), MAPPING_LOCKED)
expect("observed survives refused missing", b["rows"][0]["mapping"], OBSERVED)
expect("missing restated ok", record_missing(b, 9), OK)
expect("missing bad index", record_missing(b, 42), BAD_INDEX)

# selection
expect("select unmapped refused", select(b, 5), MAPPING_MISSING)
expect("select observed ok", select(b, 0), OK)
expect("selection counted", b["selections"], 1)
expect("re-select idempotent", select(b, 0), OK)
expect("idempotent re-select not counted", b["selections"], 1)
expect("select second instrument switches", (record_mapping(b, 7, "XAUUSD"), select(b, 7))[1], OK)
expect("switch counted", b["selections"], 2)
expect("entries only on active", (may_enter(b, 7), may_enter(b, 0)), (True, False))
expect("management continues on deselected", may_manage(b, 0), True)
expect("management on missing instrument", may_manage(b, 9), True)
expect("management on unknown instrument", may_manage(b, 4), True)
expect("management bad index", may_manage(b, -1), False)
expect("entries bad index", may_enter(b, 99), False)
expect("select bad index", select(b, -3), BAD_INDEX)

# clear / disarm
clear(b)
expect("cleared book selects nothing", b["active"], -1)
expect("cleared book enters nothing", may_enter(b, 7), False)
expect("cleared book still manages", may_manage(b, 7), True)
expect("mappings survive clear", b["rows"][7]["mapping"], OBSERVED)
expect("re-select after clear works", select(b, 7), OK)

# canonical list integrity
expect("canonical count", N, 10)
expect("canonical names", CANONICAL,
       ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
        "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD"])

# ---- structural source checks ------------------------------------------------

src = HEADER.read_text()
check("header exists", HEADER.exists())
check("guard ifndef", "#ifndef USTS_S2_INSTRUMENT_MANAGER_MQH" in src)
check("guard endif", "#endif // USTS_S2_INSTRUMENT_MANAGER_MQH" in src)
check("ten instruments constant", "#define USTS_S2_INSTRUMENT_COUNT 10" in src)
check("symbol max constant", "#define USTS_S2_SYMBOL_MAX 31" in src)
for name in CANONICAL:
    check(f"canonical {name} in source", f'return("{name}")' in src)

BANNED = ["OrderSend", "CTrade", "WebRequest", "FileOpen", "FileWrite", "TerminalInfo",
          "AccountInfo", "SymbolInfo", "SymbolSelect", "MarketBook", "CopyRates",
          "CopyTicks", "SendNotification", "SendMail", "#import", "StringToUpper",
          "StringToLower", "StringReplace"]
for token in BANNED:
    code_hits = [ln for ln in src.splitlines()
                 if token in ln and not ln.strip().startswith("//")]
    check(f"no {token!r} in code", not code_hits)

# exact-name policy: stored as supplied
check("mapping stores symbol as supplied",
      "b.rows[index].broker_symbol = broker_symbol;" in src)
# refusal order in RecordMapping: index -> length -> duplicate
rm = src.split("UstsS2RecordMapping")[1].split("UstsS2RecordMissing")[0]
p_idx, p_len, p_dup = (rm.find("USTS_S2_BAD_INDEX"), rm.find("USTS_S2_EMPTY_SYMBOL"),
                       rm.find("USTS_S2_DUPLICATE_SYMBOL"))
check("record order index<empty<duplicate", -1 < p_idx < p_len < p_dup)
# selection requires OBSERVED
sel = src.split("UstsS2SelectActive")[1].split("UstsS2ClearActive")[0]
check("select checks bad index first",
      sel.find("USTS_S2_BAD_INDEX") < sel.find("USTS_S2_MAPPING_REQUIRED"))
check("select requires observed mapping",
      "b.rows[index].mapping != USTS_S2_MAPPING_OBSERVED" in sel)
check("management never checks mapping",
      "mapping" not in src.split("bool UstsS2MayManage")[1].split("#endif")[0])

# ---- verdict -----------------------------------------------------------------

if FAILURES:
    for name in FAILURES:
        print("FAILED:", name)
    print(f"INSTRUMENT_MANAGER_S2 {CHECKS} checked; {len(FAILURES)} failed")
    sys.exit(1)
print(f"INSTRUMENT_MANAGER_S2 {CHECKS} checked; 0 failed")
