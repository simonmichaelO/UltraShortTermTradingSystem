# Ultra-short-term MT5 trading system

**Current release: Tickframe Offline Replay v0.8 · synthetic data only**

**Working build:** the [Tickframe Offline Workbench](Documentation/Testing/OfflineWorkbenchChecks.md) combines market replay, portfolio recovery and build readiness in one standalone HTML file. No install, terminal, or account is required to review it. It is separate from the v0.8 release.

Tickframe Offline Replay runs a seeded six-minute market simulation, shows the quoted tape, equity, decisions and coverage, and can save the exact results on your PC. All quotes, risk calculations and fills are synthetic. The existing v0.7 Local Workspace and its read-only **Sample History** database stay separate. Neither app connects to MT5, places orders or clears any native trading gate.

## Start here

1. Use the [Offline Replay Windows guide](Documentation/Installation/OfflineReplayWindows.md) to set up and start v0.8. No feed, MT5 or GitHub account is required to run it. After the one-time setup, use `Start-Tickframe-Replay.cmd` and open `http://127.0.0.1:5184/` on the same PC.
2. Try **Mixed session**, **Wide spread**, **Feed gap** or **Price shocks**, then inspect the timeline and run log. In local mode, use **Save run** and **Saved runs**. The Arena version generates examples but has no archive routes. See the [model and QA notes](Documentation/Testing/OfflineReplayChecks.md) for expected results, API behavior and gaps in coverage.
3. Back up the source using the [private GitHub plan](Documentation/Installation/HostingAndGitHub.md) only after verifying the local release. Back up your replay SQLite file separately while the app is stopped; neither the Git bundle nor a push copies it.
4. Existing [Local Workspace](Documentation/Installation/LocalWorkspaceWindows.md), [Sample History](Documentation/Testing/SampleHistoryChecks.md), [dashboard](Frontend/README.md), [Access Lab](Documentation/UserGuide/AccessLab.md) and [offline lot-size checks](Documentation/Testing/OfflineSymbolSizingChecks.md) remain available as separate milestones.
5. The [Stage 1 checklist](Documentation/Testing/DevelopmentChecklist.md), [feasibility report](Documentation/FeasibilityReport.md) and [Windows demo setup guide](Documentation/Installation/WindowsSetup.md) describe what still needs broker evidence. The offline release does not test accounts, MT5 execution, calendars, quote times or an order path.

## Project reference

- [Master specification](Documentation/MasterSpecification.md) — the supplied requirements, kept separately from engineering proposals.
- [Architecture](Documentation/Architecture/SystemDesign.md) — ownership, market/decision path, risk, communication, storage and security.
- [Living project record](Documentation/Decisions/ProjectRecord.md) — current status, versions, decisions, open issues, files and review instructions.
- [Offline two-intent restart check](Documentation/Testing/OfflineRecoveryChecks.md) — local fixture evidence and a read-only Recovery Notebook; not part of replay v0.8 or an MT5 runtime.
- [Offline paper replay](Documentation/Testing/OfflineShadowReplayChecks.md) — after-cost paper estimates on generated quotes, with an independent entry-control trace. No account, server or order path.
- [Delayed exit stress](Documentation/Testing/OfflineExitDelayChecks.md) — six controlled paper cases for stops, uncertain fills and missing quotes; no deployment changes.
- [Partial-close restart check](Documentation/Testing/OfflinePartialCloseChecks.md) — a synthetic close ledger keeps realized P/L and the open remainder together across restart; no broker or native execution.
- [Blank ten-symbol inventory](Documentation/Testing/DemoSymbolInventory.csv) — worksheet; it contains no market observations.
- [BTCUSD, ETHUSD and weekend test plan](Documentation/Testing/CryptoWeekendFeasibility.md) — planned EA expansion; not part of release v0.8 or the already compiled mapping v0.1.

## Repository layout

| Path | Purpose |
|---|---|
| `EA/Experts/`, `EA/Include/USTS/`, `EA/Tests/` | Native MQL5 entry point, module namespaces, test fixtures. Aligned with the MT5 data folder, not another EA runtime. |
| `Backend/app/`, `Backend/tests/` | Replay engine, local archive and API, alongside the independent read-only previews, sample storage and test authentication. |
| `Frontend/` | React + Vite; `OfflineReplay/`, `LocalWorkspace/`, `SampleHistory/` and `AuthLab/` each have separate builds. |
| `Documentation/` | Requirements, research, installation, user guide, stage checks and decisions. |
| `Configuration/` | Safe examples and schemas only; no secrets or runtime config in Stage 1. |
| `Backups/`, `Research/` | Instructions and clean study plans; keep private data and archives out of Git. |

Empty module directories have `.gitkeep` markers so Git preserves the structure. The **UltraShortTermTradingSystem-OfflineReplay-0.8.zip** handoff includes a clean source tree and a portable Git bundle with `main` and the milestone tags. Runtime SQLite, dependencies, generated builds and private files are not packaged.
