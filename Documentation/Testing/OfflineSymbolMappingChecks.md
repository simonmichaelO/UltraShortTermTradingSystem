# Tickframe · offline native symbol mapping v0.1

**Scope:** the approved first offline-only native slice (D-020). Stage 1 remains open. This code checks invented symbol records, not an MT5 account. It is **not** a runnable EA, broker diagnostic, order adapter, or deployment release. There are no terminal-account, price, calendar, trade, file, network, or DLL calls. Only the fixture script prints a synthetic check summary. There is no EA entry point.

## Requirements → code → checks

| Requirement | Implementation | Fixture evidence |
| --- | --- | --- |
| D-002 / D-018: require the approved eight canonical instruments and an explicit exact name for each | [`OfflineSymbolMap.mqh`](../../EA/Include/USTS/Instruments/OfflineSymbolMap.mqh) validates the full binding set before publishing a result. It compares names character by character, with no case folding, trimming, prefix matching, or suffix guessing. | Two invented profiles each resolve all eight names in the same lookalike catalog. Reordering works; a ninth code, incomplete profile, repeated key, duplicate alias, or invalid alias is refused. |
| D-018: never borrow symbol metadata from another scope or ambiguous row | Require the same synthetic fixture ID and currency label. Check that each configured name has exactly one observed fixture row with the explicit canonical code and execution label. Ignore unrelated rows; return only one catalog index after all eight pass. | Wrong fixture ID/currency, missing exact name (including an unselected instrument), duplicate exact rows with different metadata, wrong canonical code, and missing/mismatched execution are rejected with an index of `-1`. |
| D-007 / D-020: keep this slice offline and bounded | Fixed eight-binding profile, at most 64 active catalog rows. No production profile, real demo configuration, live adapter, or order path is supplied. | Zero rows reject as missing; negative or excessive counts reject before indexing. The upper bound succeeds with unrelated rows. A source guard checks the allowed local includes and calls before producing the handoff. |

The accepted fixture contract follows the mapping portion of the [Python oracle](../../EA/Tests/OfflineSymbolSizing/fixture_oracle.py): `fixture-` IDs, three uppercase ASCII currency characters, exact aliases of 1–32 characters (`A–Z`, `a–z`, `0–9`, `_`, `.`, `-`), and explicit `Market` or `Instant` labels. These labels are not inferred from any alias. This slice checks **no** lot, risk, margin, permission, fill policy, hedge flag, or order; the existing [offline sizing tests](OfflineSymbolSizingChecks.md) are separate.

## What ran, and what did not

| Check | Result |
| --- | --- |
| Source guard | Passed for the module, fixture script and flattened source. The module uses only local string operations; the script adds synthetic fixture checks and printing. |
| Arena portable fixture logic | **46 checked; 0 failed.** The actual module and [fixture script](../../EA/Tests/OfflineSymbolMapping/OfflineSymbolMapCheck.mq5) were compiled against small C++ string/print shims with GNU C++17, warnings-as-errors and undefined-behavior checks. This exercises the same ASCII fixture logic, not MQL5 compiler or MT5 runtime behavior. |
| Existing Python sizing oracle | **23 tests passed**. No changes to those fixtures or sizing decisions. |
| Windows MetaEditor | **Passed (operator-reported on the HP): 0 errors, 0 warnings.** MetaEditor version 5.00 build 6380; compile-only. |

The operator reported `Version 5.00 build 6380` and `5 Dec 2026` from the version display. The displayed date is recorded as reported, not used as the test date. The compiler summary for the standalone `.mq5` handoff was:

```text
0 errors, 0 warnings, 1269 ms elapsed, cpu='AVX2 + FMA3'
```

The elapsed time and CPU target are compiler output, not a runtime benchmark. Arena did not independently repeat the Windows compile. No native runtime test or chart attachment is in scope. The Arena harness ran without MetaEditor, MT5, a broker feed, test orders, or demo/account data. Web/replay code and release artifacts are unchanged. The HP's earlier investor-mode access and symbol observations are separate from the fixtures. A clean compile does not clear any broker permission, account, clock, calendar, Stage 1, or deployment gate.

## HP run card — compile only

1. Save **`Tickframe-OfflineSymbolMap-0.1-CompileCheck.mq5`** in a new folder such as **`Downloads\Tickframe-CompileCheck`**. It is standalone, with the header included inline. Keep it outside the MT5 data folder and your Tickframe replay folder. No install or sign-in is needed.
2. Leave **MT5 closed**. In **MetaEditor**, press **Ctrl+O**, open the saved `.mq5`, then press **F7**. Use the [local Compile workflow](https://www.metatrader5.com/en/metaeditor/help/development/compile), not debugging or the Cloud Protector.
3. Reply with the **MetaEditor build** (**Help → About**) and the **Toolbox → Errors** summary. The target is **`0 errors, 0 warnings`**. If it fails, include the first diagnostic and its line number, without the full local path or account details. Leave any generated `.ex5` in the new folder. **Do not run it, use Strategy Tester, attach it to a chart, or enable Algo Trading.**

The handed-off source SHA-256 is `3f007db524321771225b9371f79bb56f4c7fb1f1575dba8e8fc7bb306d7e4940`. A checksum match or a clean compile alone does not verify the script at runtime.

## Reproduce in Arena or a Linux development checkout

From the repository root, with Python 3 and GNU C++ available:

```sh
python3 EA/Tests/OfflineSymbolMapping/check_offline_mapping.py
python3 -m unittest discover -s EA/Tests/OfflineSymbolSizing -q
```

For a new handoff, add `--handoff LocalData/OfflineNativeCompile/Tickframe-OfflineSymbolMap-0.1-CompileCheck.mq5` to the first command. The verifier runs the guard and fixtures before inlining the exact header, writes only a new file, and reports its checksum. It does not invoke MetaEditor or include a third-party header. Generated handoff files and `.ex5` outputs are excluded from Git. Do not push while the existing remote is publicly visible.
