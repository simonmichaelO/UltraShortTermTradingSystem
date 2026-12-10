# Tickframe sample dashboard · v0.4

**Residual Scope Week:** the [standalone walkthrough](../Documentation/Testing/OfflineResidualScopeChecks.md) steps through 105 supplied facts in six sections — a gate panel (fixture second, measured skew, clock soundness, master switch, arming context, armed, reconciled, broker, authorised scopes, realised and costs paid), the supplied fact in plain words with its verdict badge, every blocking reason an entry question accumulated in its fixed order, an outstanding-scope panel naming each unprotected position, outstanding pending, unresolved request and frozen trail, a position table always listed in ticket order with nine columns, the size grids derived from that frame's own adopted-evidence ledger so a disputed re-read never appears, running refusal and evidence ledgers, six meters and all 81 counters. It renders under `default-src 'none'` with the whole week embedded in one `#residual-data` island, so it makes no request of any kind: 428 431 bytes, SHA-256 `ae5baf5f8fe1b7eaee9f4cf5eae1ae3705f198f0dfe0a4000921aaf9f7d08886`, byte-identical across builds, and verified in Chromium against the delivered file. Nothing is priced, sent or signed off.

**Floating Target Day:** the [standalone walkthrough](../Documentation/Testing/OfflineFloatingTargetChecks.md) steps through 62 supplied facts in six sections — an account panel (fixture day, proved day start, realised profit, costs and swaps paid, equity and marked equity), a supplied-fact panel with its verdict badge and its own refusal subject, a position table always listed in the binding order `FXGOLD, BTCUSD, ETHUSD` with each side, volume, entry, swap, mark and derived floating figure, a stressed-cost judge showing `cost × multiplier`, the cross-product it compares and the marked equity it compares against, a target ladder from the proved day start to the equivalent target with the latch badge, the running refusal ledger and the adopted-facts ledger, four meters and a thirty-seven counter table. The file is standalone and deterministic — inline CSS and JS, embedded fonts, no network, no server and no send path — and [`check_browser.cjs`](OfflineFloatingTarget/check_browser.cjs) drives the delivered file in Chromium against 2 035 targeted browser proofs and a per-frame comparison captured from the reducer's own replay.

**Symbol Specification Week:** the [standalone walkthrough](../Documentation/Testing/OfflineSymbolSpecificationChecks.md) steps through 138 supplied facts in six sections — a ten-instrument inventory re-derived at every step (fields observed, quote and trade windows, market state, scope), a server-clock panel (measured offset, advertised figure, proved and derived weekday, minute of the server day), an account panel (entity, terms, mode, permission and the in-scope count), a supplied-fact panel with its verdict badge and its own refusal, a one-instrument panel with the seven specification fields and that instrument's sessions, a blocking-reasons table in one fixed order, the running refusal ledger and the adopted-readings ledger, four meters and a forty-three counter table. The file is standalone and deterministic — inline CSS and JS, embedded fonts, no network, no server and no send path — and [`check_browser.cjs`](OfflineSymbolSpecification/check_browser.cjs) drives the delivered file in Chromium against 132 targeted text proofs and a per-frame comparison captured from the reducer's own replay.

**Micro-Account Sizing Week:** the [standalone walkthrough](../Documentation/Testing/OfflineMicroAccountSizingChecks.md) steps through 76 supplied facts in six sections of one synthetic ten-dollar account, with a standing-caps panel (the four caps re-derived from the current equity, each shown with how much of it is already used), an account panel (equity, position risk, carried risk, margin used and free single-entry risk, plus an over-cap line naming a position a mark pushed past its limit), a supplied-fact panel that shows the step exactly as it arrived next to a verdict badge and the list of every cap or grid rule it breached, an exposure panel with the open positions and the carried buckets side by side, the three volume grids with their minimum, step and maximum in lots, a refusal table that keeps the equity each refusal was judged under, a ledger of only the capital moves, carries and closes that actually changed the book, four meters for judged, accepted, refused and floored candidates, and a counter table for all twenty week counters. The file is standalone and deterministic — inline CSS and JS, embedded fonts, no network, no server and no send path — and [`check_browser.cjs`](OfflineMicroAccountSizing/check_browser.cjs) drives the delivered file in Chromium against 188 targeted text proofs captured from the reducer's own replay.

**Command Channel Week:** the [standalone walkthrough](../Documentation/Testing/OfflineCommandChannelChecks.md) steps through 72 observations in six sections of one synthetic mailbox week, with a standing-refusal panel (the checks that would refuse a command at this step, in the reducer's own order, plus the permanent “caps cannot move”), a state ladder that marks the acknowledged, last-applied and requested states separately and adds a pending-switch pill, a transport panel with the mailbox, heartbeat age and three alert sink badges, a sequence panel with the consumed numbers and nonces and the replay, out-of-order and gap counters, a receipt panel that shows the answer, the named reason, the state acknowledged afterwards and what that command kind needs, and a counter table for all eighteen week counters. The file is standalone and deterministic — inline CSS and JS, embedded fonts, no network, no server and no send path — and [`check_browser.cjs`](OfflineCommandChannel/check_browser.cjs) drives the delivered file in Chromium against 123 targeted text proofs captured from the reducer's own replay.

**Account Protection Week:** the [standalone walkthrough](../Documentation/Testing/OfflineAccountProtectionChecks.md) steps through 96 observations in six sections of one synthetic week under imperfect conditions, with a protection-state panel (account mode, six dependency badges, last startup, proved or derived day start), a capital-movement ledger that shows the day re-basing, the entry-gate badges, three per-symbol session cards, the latch meters and caps, and the supplied-proof panel. Every frame is precomputed by the reducer; the view sends nothing and needs no API.

**Safety Gate Week:** the [standalone walkthrough](../Documentation/Testing/OfflineSafetyGatesChecks.md) steps through 112 observations in six sections of one synthetic week, with the entry-gate badges, three per-symbol session cards (table versus feed versus effective), the last intent and its answer, the latch meters and caps, and the supplied-proof panel. Every frame is precomputed by the reducer; the view sends nothing and needs no API.

**Two-Position Trailing:** the [standalone walkthrough](../Documentation/Testing/OfflineMultiTrailChecks.md) trails two proved residuals on one tape across 32 snapshots in three scenarios, with a leg card each (own chart, own gates), a shared-tape panel, account-wide request-ID counters and a no-netting ledger. One quote suggests on both legs; proof, freshness and fallbacks never cross legs, and a locked gain is never a credit. It is read-only and needs no API.

**Adaptive Trailing:** the [standalone walkthrough](../Documentation/Testing/OfflineTrailingStopChecks.md) derives adaptive trailing suggestions on one verified residual across 23 snapshots in three scenarios, with a suggestion ledger, a trail chart and the proof gates that still have to clear. A suggestion is never a stop: receipts, retracements, restarts and crossed quotes prove nothing. It is read-only and needs no API.

**Stop & Close Race:** the [standalone walkthrough](../Documentation/Testing/OfflineStopCloseRaceChecks.md) interleaves a stop proposal with a partial close on one verified residual across 27 snapshots in three scenarios. Receipts, old-size reads and crossed quotes never become proof. It is read-only and needs no API.

**Stop Recovery:** the [standalone walkthrough](../Documentation/Testing/OfflineStopRecoveryChecks.md) compares confirmed, reported and pending stop prices through restart, with cost-aware break-even and disputed or missing evidence. All 18 snapshots are read-only and need no API.

**Position Continuity:** the [offline walkthrough](../Documentation/Testing/OfflinePositionContinuityChecks.md) shows 18 snapshots of open versus closed volume, close fees, other entry reserves and the current account join. It is read-only and requires no API.

**Paired-order Review:** the [standalone review](../Documentation/Testing/OfflinePairedOrdersChecks.md) shows two distinct reservations, the account projection and proof freshness across restart. It offers 21 precomputed snapshots in three scenarios and has no API, trading controls or MT5 integration.

**Late-fill Recovery:** the [read-only notebook](../Documentation/Testing/OfflineEntryHistoryChecks.md) explores a delayed fill, an unobserved price and a disputed release using 26 precomputed snapshots. It is a separate standalone file, not an API or MT5 integration.

**Execution Workbench:** the [new standalone review file](../Documentation/Testing/OfflineExecutionChecks.md) adds six mock order timelines to the earlier synthetic replay, portfolio recovery and readiness views. The [original Offline Workbench](../Documentation/Testing/OfflineWorkbenchChecks.md) is unchanged. Neither file needs an API or MT5, and neither replaces the builds below.

**Offline Replay v0.8:** `npm.cmd run build:replay` creates `OfflineReplay/dist`. `npm.cmd run test:replay` checks input and response handling; `npm.cmd run test:replay-browser` starts both profiles with disposable data. Run the app through the [Windows guide](../Documentation/Installation/OfflineReplayWindows.md) or the stateless Arena preview. Nothing below is replaced.

**Local Workspace v0.7:** `npm.cmd run build:local` writes `LocalWorkspace/dist` and adds **Sample History** to the same dashboard without replacing `dist`, `SampleHistory/dist` or `AuthLab/dist`. Use the [Windows run card](../Documentation/Installation/LocalWorkspaceWindows.md) to run it against the existing local sample database. This guide below still applies to the standalone dashboard.

The regular dashboard shows **simulated data only**. Overview account metrics, both positions views and position details, and Analytics’ Account snapshot read from the [sample API](../Backend/README.md#sample-snapshot-contract-v1). The chart, watchlist, trade history, per-instrument statistics and shadow decisions remain prewritten examples. The separate [Access Lab](../Documentation/UserGuide/AccessLab.md) does not authenticate the regular dashboard and is unchanged. The [Sample History preview](../Documentation/Testing/SampleHistoryChecks.md) builds independently with `npm run build:history` and does not replace the v0.4 dashboard.

## Try the sample feed in Arena

In **Tickframe sample dashboard v0.4 → Overview**, select **Delayed sample** under **Sample data feed → Delivery test**. The badge should change to **Stale** while sample amounts remain visible. Nothing is installed and nothing is sent to MT5. The test selection stays in the current tab; it does not affect anybody else's preview.

| State | What it means |
|---|---|
| **Fresh** | The read-only API recently delivered a usable sample. It does not mean the figures are live. |
| **Stale** | The example was delivered late, has aged past its delivery window, or is the last valid sample after a failed check. Numbers may remain visible, labelled stale. |
| **Unavailable** | There is no verified sample for the current delivery test. The account cards show dashes and the positions section does not show a count. This is different from a valid sample with zero open positions. |

**Normal delivery** returns to the regular read. **Simulated outage** demonstrates Unavailable without taking the Web API status endpoint down. **Check now** retries the selected case. **Example as of** names the fixed fictional moment; **Sample published** is the separate delivery timestamp. **Web API: Online** confirms only the status endpoint answered. **MT5 not connected** and **Live entries: Locked** are unchanged.

Other preview actions work as before: choose an instrument and intensity in **Trading controls**; explore 1D/7D/30D on the illustrative chart; open a sample position to inspect its values; or filter **Trade history** and download **Sample CSV** (`SIMULATED_FIXTURE`). The emergency switch is a browser-only latch, not an MT5 command. **Settings → Reset preview** clears local preview preferences. A new preview URL starts with that origin’s browser preferences; it does not copy the old preview's settings.

## Run on Windows (optional)

The online preview is enough to review this milestone. For working sample numbers, first extract the source archive and follow the [combined FastAPI + UI guide](../Backend/README.md#run-the-combined-preview-on-windows-optional). The steps below run the UI by itself for design work; the API badges and sample numbers are unavailable in this mode. Neither mode needs MT5 or a broker account.

1. Save the **UltraShortTermTradingSystem-WebSample-0.4.zip** in **Downloads**. In File Explorer right-click the ZIP → **Extract All…**. Extract to a folder you can find, for example `Downloads\Tickframe-WebSample`. The project is under `UltraShortTermTradingSystem\Frontend`. Do not overwrite an existing working copy; this is a separate snapshot. Keep the portable Git bundle if you want to retain the history; the method in the [Windows project guide](../Documentation/Installation/WindowsSetup.md#git-and-the-starter-package--after-the-demo-check) applies using `UltraShortTermTradingSystem-web-sample.bundle` instead of the Stage 1 bundle and a new destination folder.
2. At [nodejs.org](https://nodejs.org/en/download) select a current **LTS** version (22.12+), Windows **Installer (.msi)** and your architecture, normally **x64**. Node runs the development tools; npm installs the pinned project packages. Open the installer → **Next** → accept the license → keep default features, including npm and adding to PATH → **Install → Finish**. No extra native-build tools are required. Open a **new** PowerShell from Start and verify:

   ```powershell
   node --version
   npm.cmd --version
   ```

3. In File Explorer open the extracted project's `Frontend` folder. Right-click a blank part of the folder and choose **Open in Terminal**. If that option is missing, type `cd ` in PowerShell followed by the quoted full path to `Frontend`, then press Enter. Run these lines one by one:

   ```powershell
   npm.cmd ci
   npm.cmd run dev
   ```

4. In your browser, open the **Local** address printed by Vite, normally `http://localhost:5173/`. Success means the **Tickframe Overview** renders with **Simulation preview** visible. The Web API and the sample feed will be unavailable in this UI-only mode; the prewritten charts and history will still work. Keep the PowerShell window open while using the site; press **Ctrl+C** in it to stop.

| If this happens | What to do |
|---|---|
| `node` or `npm.cmd` not recognized | Reopen PowerShell after installing Node; confirm it was added to PATH. |
| PowerShell script policy blocks `npm` | Use `npm.cmd` as shown. There is no need to disable security settings. |
| `Could not read package.json` | Check the prompt ends in `Frontend`; `Get-ChildItem package.json` should find it. |
| The browser can't reach the site | Make sure the terminal is still running. Use the exact **Local** address it prints if 5173 was already taken. |

## Review and verification

- Entry: `index.html`, `src/main.jsx`, `src/App.jsx`. Components and views live in `src/components/` and `src/pages/`; `src/services/preview-model.js` holds prewritten chart/market examples and local preference validation. The account and positions client is `src/services/sample-api.js`; polling lives in `src/hooks/useSampleFeed.js`. `src/styles.css` and bundled fonts control the responsive layout; font licenses are checked in with the assets.
- `npm.cmd run build` creates a static bundle in `dist/`. `npm.cmd test` runs the settings, status and sample-feed tests.
- For interactive tests, run the **combined preview** on port 5173 using the Backend guide, and open another terminal in `Frontend`. Run `npx.cmd playwright install chromium`, then `npm.cmd run test:browser`. Set `$env:PREVIEW_BASE_URL` if using another port. In Linux CI, Playwright may also need its browser system libraries.
- In Arena the combined preview is served by FastAPI. The Vite `*.e2b.app` allowlist is only for fixture-only frontend development in Arena. The default Windows dev command listens locally. Neither mode is a production deployment or an authentication boundary.

The independent status client remains in `src/services/status-api.js` and `src/hooks/usePreviewStatus.js`. See the [v0.4 QA handoff](../Documentation/Testing/WebSampleChecks.md). Production identity, durable storage, access review and the native EA bridge remain separate work; this preview does not implement them or enable trading.
