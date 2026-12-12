# Attached source patch — reconciliation into the existing workspace

## Inspection and provenance

Read all three attachments in full before editing. Repository: Tickframe / UltraShortTermTradingSystem,
branch `main`, initially clean at `3f2145e89c0e2bf2c2daf706f6646dd4b6671500`.
The attached handoff was based on `d3d097ff3cf6b9ee3d7419a85c4528df39f1477d`, an older snapshot.
Its archive hash and earlier test results are **supplied historical evidence**, not independently
verified ZIP contents or current GitHub state. No ZIP was requested, unpacked or used to replace
this checkout. The attachment dates are preserved as source metadata.

## Exact disposition of patch targets

| Target | Before | Action |
|---|---|---|
| `EA/Experts/TickframeFoundation.mq5` | Absent | Created with exact supplied fenced content |
| `EA/Tests/Stage2Foundation/README.md` | Absent; directory already had newer code | Created with exact supplied fenced content; existing directory contents retained |
| `EA/Tests/Stage2Foundation/test_compile_only_source.py` | Absent | Created with exact supplied fenced content; all five tests retained unchanged |
| `EA/README.md` | Newer workspace document | Appended supplied `Compile-only foundation handoff` section once; entire prior content preserved |
| `Documentation/Decisions/ProjectRecord.md` | Newer workspace record | Appended supplied `Sandbox handoff preparation · 2026-12-12` section once; entire prior content preserved |

No existing target needed an overwrite or conflict resolution. No supplied section was already present.
No patch target was skipped. The existing `Stage2Foundation/` directory was deliberately merged by
adding missing files, not replaced. File-content comparison against the three fenced payloads: **3/3 match**.
An initial extraction helper stopped before either documentation append because it incorrectly treated
an inner Markdown heading as an outer section boundary. The extraction was corrected; no existing
content was overwritten and neither append was duplicated.

## Newer work preserved

- Account detector, instrument book, supplied quote pipeline, recovery-state validator and event FIFO.
- `Stage2Foundation/check_native_sources.py` and `UstsFoundationScenarioCheck.mq5` unchanged by reconciliation.
- Authoritative risk baseline and its 75 tests, Backend/Frontend implementations and all older reducers.
- All 18 digest-pinned standalone walkthroughs, existing records, operator evidence and gates.

Additional reconciliation housekeeping:

- Archived the three attachments byte-for-byte under `Documentation/Handoff/` using their original
  names, clearly retaining their historical/supplied status. This report is new current-run evidence.
- Extended `EA/Tests/run_offline_checks.py` to run the foundation static unittest suite on every full
  regression; no existing suite or checker was removed or weakened.

## Actual commands and results

From repository root:

```sh
python3.13 -B -m unittest discover -s EA/Tests/Stage2Foundation -p test_compile_only_source.py -v
# 5 passed, unchanged supplied source guards
python3.13 -B EA/Tests/run_offline_checks.py
# 986 existing offline Python tests across 23 suites, plus 5 foundation static tests
# old portable native checks 46/59/66; account/instrument mirror checks 94/79
# exact-source assertions 24/98/54/67/544/27 = 814 passed; mutations 28/28 caught
# Backend 240 passed, one telemetry dependency deprecation warning
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
# 18/18 OK
git diff --check
# tracked modifications passed; staged imported files retain intentional supplied whitespace
# (Markdown hard-break spaces in the audit and trailing blank lines in fenced payloads)
git -c core.whitespace=-blank-at-eol,-blank-at-eof diff --cached --check
# passes while preserving exact supplied file contents; no source/test rule is weakened
```

From `Frontend/`:

```sh
node --test tests/preview-model.test.js tests/status-api.test.js tests/sample-api.test.js OfflineReplay/tests/*.test.js
# 19 passed (15 root tests + 4 replay tests)
```

No Vite rebuild, browser proof, MetaEditor compilation, native terminal runtime or broker test was
performed. The C++ shim compiles synthetic fixtures on the host; it does not compile or execute the
new `TickframeFoundation.mq5` scaffold. Backend results include Auth Lab; unlike the older supplied
audit's limited 136-test run, the current full suite completed.

## What the patch establishes

A deliberately non-runnable source scaffold now exists. Its `OnInit` returns `INIT_FAILED`, `OnTick`
is empty, and its supplied static guards pass. This does **not** establish a production EA,
MT5 integration, native storage, position protection, actual execution or profitability. The five
static tests do not constitute an exhaustive security proof or MetaEditor evidence.

T0–T2 prerequisites, T7, D-007 and all existing safety gates remain unchanged. No terminal/account
reads, quote collectors, timers, network calls, order APIs or position mutations were added to the
scaffold. Never attach it or execute a generated `.ex5`. No hosting purchase or deployment occurred.
No private remote update is claimed.

## Continuation

After reconciliation, continue safe source-level checkpoint encoding/validation and fault tests in
separate modules, never by making this scaffold runnable. Storage-adapter crash consistency,
trusted generation floors and the future non-sending intent/lifecycle integration remain separate
work. No new operator action, broker credential or approval is needed for that sandbox-safe work.
The already-issued read-only T1/T2 evidence task remains unchanged; no new probe or compile task is
issued here.


## Completed safe continuation after the patch commit

Reconciliation was committed locally as `ebc7cc4`. Then, without changing the three exact supplied
files or any pre-existing native header, added:

- `EA/Include/USTS/Recovery/UstsCheckpointCodec.mqh`: bounded canonical in-memory checkpoint
  encoding/decoding with safe integer parsing and Adler-32 accidental-corruption detection.
- `EA/Tests/Stage2CheckpointCodec/UstsCheckpointCodecCheck.mq5`: a separate compile-only synthetic
  probe; it is not the foundation scaffold and was not compiled or executed by MetaEditor.
- `EA/Tests/Stage2CheckpointCodec/check_checkpoint_codec.py`: source allowlist, exact-source portable
  C++ check, independent Python zlib vectors and eight deliberate safety mutations.
- `Documentation/Testing/Stage2CheckpointCodecChecks.md`: exact format/trust contract and evidence.
- Regression-runner integration and current status/evidence documentation updates.

Additional actual command:

```sh
python3.13 -B EA/Tests/Stage2CheckpointCodec/check_checkpoint_codec.py
# 251 assertions passed; 8/8 mutations caught; independent zlib vectors 2/2
python3.13 -B -m unittest discover -s EA/Tests/Stage2Foundation -p test_compile_only_source.py -v
# 5 supplied tests passed again after development
python3.13 -B EA/Tests/run_offline_checks.py
# complete rerun passed: 986 offline tests + 5 static tests; 7 script checkers
# Backend 240; exact-source foundation 814 + codec 251 = 1,065
# original mutations 28/28 + codec mutations 8/8 = 36/36
```

Rechecked the three patch source/test/README payloads against the upload: **still 3/3 exact**.
Every pre-existing native header is byte-identical to the pre-reconciliation commit. Archived
attachments remain byte-identical to their uploads. The pinned manifest remains **18/18 OK**.
Adler-32 is not authentication, and successful decode is not native durable-write evidence.
No scaffold runtime, native MetaEditor compile, broker contact or stage-gate bypass occurred.

Next safe development is the native storage adapter and fault harness; actual filesystem durability
and trusted context/generation ownership are not yet implemented. The non-sending intent interface
and lifecycle coordinator follow. No new owner action is required for those source-level tasks.
