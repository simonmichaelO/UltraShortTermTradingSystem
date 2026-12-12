# Tickframe workspace reconciliation — Arena Agent Mode

You are already operating inside my existing Tickframe / UltraShortTermTradingSystem workspace. The attached `Tickframe-Source-Patch-2026-12-12.md` is the ZIP-free text patch prepared from a separate working copy of the 2026-12-10 source snapshot. The attached `Tickframe-Build-Audit-Report.md` documents the audit and test evidence.

## Your task

Safely reconcile the patch with the current workspace. Do not ask me to upload or unpack a ZIP. The patch contains the exact content for three new files and two documentation append sections.

## Mandatory procedure

1. Inspect the current workspace, Git status, branch and latest commit before changing anything.
2. Read the full source patch and audit report.
3. Confirm this is the Tickframe project. Do not import requirements from my other trading projects.
4. Compare every target path in the patch with the current workspace. Preserve newer or more complete workspace work.
5. Create missing files at the exact paths. For the two existing documentation files, append only the supplied sections if absent; never replace the full files.
6. If a target already exists with different content, inspect and merge deliberately. Report the conflict rather than overwriting blindly.
7. Run the five Python static source-guard tests if the environment supports them. Also run relevant existing offline tests where practical. Do not weaken or delete tests.
8. Report files created, appended, merged, skipped or conflicted, plus actual test commands and results.

## Non-negotiable safety

- The new `EA/Experts/TickframeFoundation.mq5` is deliberately non-runnable: `OnInit` returns `INIT_FAILED` and `OnTick` is empty. Do not turn it into an operational EA as part of applying this patch.
- Do not add account reads, symbol/quote collection, network calls, order APIs, position mutation, timers or broker-facing behaviour to this scaffold.
- Do not compile or attach it unless the existing operator evidence process formally authorises the required step. Never execute a resulting `.ex5` under this compile-only instruction.
- Do not run collectors, probes, demo orders, live orders, deployment or hosting purchases. Do not request broker credentials.
- Preserve the existing Stage 1 evidence gates, T0-T2 prerequisites, T7 gate and D-007 permission decision.
- Offline/synthetic tests do not establish broker behaviour or profitability.

## Project status

The patch is a small handoff delta, not a completed product. It does not supply a production EA, native order path, real broker integration, production dashboard controls or deployment. Do not claim Tickframe is complete. After reconciliation, continue safe source-level work already permitted by the repository's authoritative specifications and roadmap. Do not stop after every small coding batch to ask me to type “continue”; pause only at a genuine operator, permission or approval gate.

## Required response

Give me a concise reconciliation report listing:
- files created, appended, merged, skipped or conflicted;
- newer workspace work preserved;
- exact tests run and their results;
- what the patch does and does not establish;
- the next safe development work;
- any genuinely necessary action from me, with beginner-friendly instructions.
