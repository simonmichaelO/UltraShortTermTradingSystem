# Tickframe · 10-symbol offline mapping v0.2

**Status: local fixture checks passed; HP MetaEditor compile passed as reported by the operator.** This is the first code checkpoint for D-021. It adds `BTCUSD` and `ETHUSD` to the original eight in a separate synthetic profile. The eight-symbol v0.1 source, tests and HP compile evidence are unchanged.

## What this checks

[`OfflineSymbolMapV2.mqh`](../../EA/Include/USTS/Instruments/OfflineSymbolMapV2.mqh) requires ten distinct canonical instruments, ten explicit aliases, and exactly one observed row for each alias in the same invented fixture and currency scope. It validates the row's canonical name and explicit execution label. Exact comparison is case- and whitespace-sensitive. A failure in **any** binding returns a rejection and catalog index `-1`, even if the requested binding otherwise matches. No eight-name fallback is allowed. A successful index refers only to the supplied fixture, not to a terminal symbol.

| Check | Result |
| --- | --- |
| v0.2 portable host harness | **59 passed: 22 accept cases and 37 rejection cases.** Two complete profiles, reordered bindings, catalog bounds, each required row missing, alias ambiguity, conflicting metadata, foreign scope, and refusal of `BTCUSDT` and `ETHBTC`. |
| v0.1 regression | **46 passed** via its portable host harness; its previous HP compile is a separate result. |
| Python sizing regression | **23 passed**; no sizing changes. |
| Native Windows compile | **Passed on the HP as reported: `0 errors, 0 warnings`.** Native execution is not part of this checkpoint. |

```text
0 errors, 0 warnings, 1490 ms elapsed, cpu='AVX2 + FMA3'
```

This is the operator's v0.2 compile summary, not an Arena compile or a runtime benchmark. No different MetaEditor build was reported with this summary; the separately reported 5.00 build 6380 belongs to the earlier v0.1 record.

The portable harness compiles the same fixture source with C++17 and small local string/print shims, using warnings-as-errors and undefined-behavior checks. It does not compile MQL5 or validate MT5 runtime behavior. The source guard checks allowable calls and directives before emitting a standalone source. Neither the resolver nor the fixture connects to the terminal, reads quotes/specifications, loads account data, or sends orders. Weekend/session eligibility and crypto sizing are [separate Python fixture work](OfflineWeekendEligibilityChecks.md), not verified by mapping success. Stage 1 and all broker-use gates remain open or on hold as before.

## HP run card — compile only

1. Download **`Tickframe-OfflineSymbolMap-0.2-CompileCheck.mq5`** and save it in a new folder such as **`Downloads\Tickframe-CompileCheck-v0.2`**. It is standalone. Do not replace the v0.1 file or put it in the MT5 data folder.
2. Leave MT5 closed. In **MetaEditor**, click **File → Open** and select the new v0.2 file. Click **Compile** or press **F7**.
3. In **Toolbox → Errors**, report the summary (`0 errors, 0 warnings` is the target). If it fails, share only the first diagnostic and line number, without the full path; if the MetaEditor build changed from the previously reported 6380, include the new build.

Leave any `.ex5` in that folder. **Do not run it, use Strategy Tester, attach it to a chart, or enable Algo Trading.** No sign-in or additional installation is needed.

Standalone source SHA-256: `613ab4ee8ddbaef7a87ce4a4ddda7094fd44eb154a773d9bdfee2f55e218bc84`.

## Reproduce the checks

From the project root with Python 3 and GNU C++ available:

```sh
python3 EA/Tests/OfflineSymbolMapping/check_offline_mapping_v2.py
python3 EA/Tests/OfflineSymbolMapping/check_offline_mapping.py
python3 -m unittest discover -s EA/Tests/OfflineSymbolSizing -q
```

To generate a separate copy of the handoff after the checks, add `--handoff LocalData/OfflineNativeCompile/Tickframe-OfflineSymbolMap-0.2-CompileCheck.mq5` to the first command. The exporter refuses to overwrite an existing file. No release, database, or remote source change was made.
