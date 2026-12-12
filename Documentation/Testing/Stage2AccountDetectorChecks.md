# Stage 2 account detector checks

**S2-01 · Account detection and mode classification, non-sending by construction.** The first
production-path Stage 2 increment: [`EA/Include/USTS/Data/UstsAccountDetector.mqh`](../../EA/Include/USTS/Data/UstsAccountDetector.mqh)
classifies **supplied** account facts into one approved combination or one of five named refusals,
in a fixed order. The portable check
[`EA/Tests/Stage2AccountDetector/check_account_detector.py`](../../EA/Tests/Stage2AccountDetector/check_account_detector.py)
mirrors the decision table in Python over 38 synthetic cases and verifies the MQL5 source
structurally (guard, banned-call scan, required constants, refusal order in code), plus compile-probe structure: **94 checks,
0 failures**. Run: `python3 EA/Tests/Stage2AccountDetector/check_account_detector.py` →
`ACCOUNT_DETECTOR_S2 94 checked; 0 failed`, exit 0.

## Semantics

- **Only one combination is approved:** retail-hedging margin mode **and** demo trade mode **and**
  an observed opposite-position permission **and** sane figures. This restates the Master
  Specification's hedging requirement and the D-039 rule that anything else disarms and names its
  own gate. Approval classifies the account; **it arms nothing** — arming stays a Stage 5 gate
  question with its own proofs.
- **Fixed refusal order:** `facts_incomplete` → `margin_mode_refused` → `trade_mode_refused` →
  `opposite_not_permitted` → `figures_refused`. An unknown fact is never a pass: trade mode,
  margin mode and the opposite-position permission are mandatory observations (T5), and an
  out-of-range value counts as unknown.
- **Non-live by default:** a real-money account is refused at classification, before any figure is
  read; a contest account is refused as unverified scope. Neither refusal can be adapted around
  inside this header.
- **Figures:** leverage within `[1, 3000]`; balance, equity and free margin non-negative; free
  margin above equity is refused as a mis-read or unsettled credit rather than interpreted.
  Equity above balance (floating profit) is normal and **not** refused here — floating semantics
  belong to the floating-target rules, not to classification.
- **Currency:** an unobserved account currency does not refuse the classification, but
  `currency_is_observed=false` travels with the verdict so no downstream consumer can mistake an
  assumed currency for an observed one.
- **No terminal dependency:** the header calls nothing — no account/symbol/terminal read, no
  order, file, socket, notification or trade class — so the same table is testable portably now
  and the later instrumented build fills `UstsS2AccountFacts` from terminal reads in the caller.
  The banned-call scan enforces this on every run.

## Limits of this evidence

IMPLEMENTED + UNIT TESTED (portable mirror) — **not COMPILED**: no MetaEditor exists in this
environment, so the MQL5 source has no native build evidence until the operator runs the T7
compile-only task. The dedicated `UstsAccountDetectorCheck.mq5` probe now exists and passes
24 assertions through the exact-source portable C++ shim; see the
[foundation check report](Stage2FoundationChecks.md). The original pre-probe mirror result was
78 checks; the current 94 includes 16 additional probe-structure checks. Nothing here is DEMO VERIFIED: the real account's mode, permission and currency
remain T5 observations, and a classified fixture approves no account. No stage is signed off.
