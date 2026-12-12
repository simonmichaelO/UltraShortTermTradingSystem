# Native checkpoint codec — safe continuation after handoff reconciliation

## Scope and acceptance

The attached handoff was reconciled first; see the [exact reconciliation report](../Handoff/ReconciliationReport.md).
The next safe work is a **separate memory-only checkpoint codec**, not a change to the non-runnable
`EA/Experts/TickframeFoundation.mq5`. The three supplied source/test/README payloads remain exact.
No terminal, file, network, clock, order or position API is added by this continuation.

Sources:

- [`EA/Include/USTS/Recovery/UstsCheckpointCodec.mqh`](../../EA/Include/USTS/Recovery/UstsCheckpointCodec.mqh)
- [`EA/Tests/Stage2CheckpointCodec/UstsCheckpointCodecCheck.mq5`](../../EA/Tests/Stage2CheckpointCodec/UstsCheckpointCodecCheck.mq5)
- [`EA/Tests/Stage2CheckpointCodec/check_checkpoint_codec.py`](../../EA/Tests/Stage2CheckpointCodec/check_checkpoint_codec.py)

Acceptance criteria: bounded canonical representation; no ambiguous numeric coercion; exact scope,
peak and latch roundtrip; safe integer parsing at the MQL5 signed-long maximum; malformed/truncated/
corrupted input rejected without leaving a previous valid checkpoint in the output; independent
checksum vectors; source guards and deliberate safety mutations. All are portably tested below.

## Encoding contract, version TFCP1

One ASCII record, one final LF, no BOM or CRLF normalisation:

```text
TFCP1|scope|environment|generation|server_day|day_start_cents|peak_cents|target_latched|drawdown_latched|checksum\n
```

- `scope`: opaque local alias of 1–64 ASCII letters/digits/underscores/hyphens. No path separators,
  pipes, whitespace or controls. It must not be a credential or actual account number.
- `environment`: exactly `demo` or `paper`, never `real` or inferred from a name.
- `generation`: 1 through the existing recovery bound 2,147,483,647.
- Broker day/start/peak: positive decimal signed-long values, peak at least the starting equity.
  No inferred rollover or cash-flow rebasing. All money uses the existing supplied minor-unit
  convention; this codec does not convert account currencies or determine precision.
- Numeric tokens contain digits only: no signs, leading zeroes (except the standalone `0`),
  exponents, decimal points, padding or whitespace. Multiplication/addition overflow is preflighted
  before each parsed digit, including at 9,223,372,036,854,775,807.
- Both latch tokens are exactly `0` or `1`.
- `checksum`: canonical decimal Adler-32 over the prefix through the pipe immediately before
  the checksum. LF is the required terminator and is not checksummed. Range 0..4,294,967,295.
- Entire decoder input is bounded to 256 characters before scanning. Encoder shape bounds imply
  an output under that limit even with maximum alias, counters and money figures together.
- No runtime context, manual authorisation, connection status, reconciliation freshness or
  unresolved-intent proof is encoded. A file payload must not preserve live arming state.

Example independently checked with Python `zlib.adler32`:

```text
TFCP1|fixture-account|demo|7|100|10000|15000|0|0|3067678864
```

The encoder clears its output before validating input. The decoder resets its output before any
validation and publishes a candidate only after every field and checksum succeeds. Failed decode
therefore cannot leave a formerly valid checkpoint available for accidental reuse. Token parsing
also guards negative/end cursors; the numeric primitive resets its result on failure.

## Trust boundary — checksum is not authentication

Adler-32 detects many accidental corruptions; it is **not** a cryptographic signature, identity
proof or tamper-proof store. A malicious writer can change a record and recompute it. This is not
an ad hoc command-authentication scheme and must not be used as one.

Successful decode does NOT by itself justify setting `integrity_verified=true` on the existing
recovery API. A future local storage owner must separately establish file identity/provenance,
closed-file write/readback correctness, generation floor and lifecycle ownership. Scope comparison,
retained-latch/peak checks and reconciliation still belong to
[`UstsRecoveryState`](Stage2RecoveryAndEventsChecks.md). Tests explicitly show that decoding a
well-formed record neither supplies integrity evidence nor bypasses a newer trusted generation floor.
A checksum cannot reveal an older but internally consistent backup when no trusted floor survives.

No disk write, atomic rename, flush guarantee, crash-safe transaction, key management, native
checkpoint discovery, pending/deal/position ledger or actual restart is implemented here. Truncated
strings model byte-level torn payloads, not real Windows filesystem crash behaviour. This is only
the daily-state checkpoint envelope, not a complete account-recovery file schema.

## Actual verification

```sh
python3.13 -B EA/Tests/Stage2CheckpointCodec/check_checkpoint_codec.py
# CHECKPOINT_CODEC_MQ5 251 checked; 0 failed
# CHECKPOINT_CODEC mutations caught 8/8; independent zlib vectors 2/2
```

The checker reuses the existing recovery source guard, inlines the exact dependency/header/probe,
and uses the established C++ string shim plus a local `IntegerToString` equivalent. It requires
64-bit host `long`, warnings-as-errors and undefined-behaviour sanitisation. It does not compile
or execute `TickframeFoundation.mq5` or use a MetaEditor/MT5 runtime.

The 251 assertions cover:

- Independent demo/paper checksum vectors and published Adler empty/Wikipedia vectors.
- All four target/drawdown latch combinations.
- Every strict truncation of the 60-character golden record; every one-character replacement.
- Missing/extra terminators, concatenated records, unknown schema/token count, empty/invalid scope,
  path/delimiter/control injection and noncanonical environment.
- Zero/oversized generation, missing broker day/baseline, reduced peak, negative/signed/float/empty/
  padded/overflowing numeric tokens and invalid booleans.
- Checksum missing, leading-zero and range errors.
- 64/65-character alias boundary, overall input bound, signed-long maximum, worst-case full shape
  and preflight integer overflow; invalid token cursors and cleared outputs.
- Recovery integrity/generation restrictions remaining effective after successful decode.

All **8/8 mutations** were caught: skipping checksum comparison, permitting padded numbers, retaining
stale decode output, dropping either latch, allowing real environments, lowering the peak constraint
and accepting unknown schema. These add to, rather than replace, the existing 28 mutation checks.

The unified offline runner now runs the five supplied scaffold tests and seven script checkers,
including this codec. Current exact-source assertion total: **814 + 251 = 1,065**; deliberate
mutations **28 + 8 = 36/36**. They remain synthetic/portable evidence only.

## Next safe work and gates

Next: native local storage adapter and fault harness for interrupted writes, close/readback failure,
corruption, identity, stale generations and trusted lifecycle ownership. Then non-sending intent
interface/coordinator integration. These are not reasons to alter the scaffold or bypass Stage 1.

T0–T2 prerequisites, T7, D-007 and the broker/order gates are unchanged. No new operator task,
compile permission, credential, broker access or purchase is required for further sandbox-safe
source work. Do not compile the scaffold or any new native handoff until the applicable operator
process authorises it; never attach/execute a resulting `.ex5` under a compile-only instruction.
The product is still incomplete and not ready for demo-order or live deployment.


## Subsequent source-level storage increment

The [storage adapter source and mock/host-file harness](Stage2CheckpointStoreChecks.md) now implement
new-generation write/readback/publication and exact-generation load. The codec itself remains unchanged.
Those tests do not establish native Windows/MT5 durability, provenance or safe runtime integration.
