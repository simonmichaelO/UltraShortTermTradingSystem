# Living project record

| Field | Current value |
|---|---|
| Stage | Stage 1 in progress. Operator reported a read-only Standard demo login, MT5 build 6316, MetaEditor, eight partial specifications and Calendar visibility. Account permissions, exact specs, fresh quotes, server clock/sessions and calendar freshness remain open. Offline Replay v0.8 save/restart/restore are operator-confirmed on Windows, separate from the Arena tests; the Windows Wide spread case is unconfirmed. No Stage 1 or Stage 6 sign-off. |
| Starter version | `stage1-v0.1` (documentation and non-executable scaffold) |
| EA, API and dashboard versions | No runnable EA. `offline-replay-v0.8` and `offline-symbol-sizing-v0.1` (synthetic only); opt-in `web-local-workspace-v0.7`; separate dashboard `web-sample-v0.4`, `web-auth-lab-v0.3.2`, offline storage `web-storage-lab-v0.5`, and Sample History `web-sample-history-v0.6`. All use synthetic data only. |
| Source control | Earlier Windows restore (`d55f065`, nine tags) and v0.7 push (`1aba03f`) were operator-reported. The v0.8 fast-forward completed; the last ref audit matched GitHub `main` and `offline-replay-v0.8` to `2ff16c5` and `offline-symbol-sizing-v0.1` to `32cdb4c`. GitHub was publicly readable at that audit, contrary to the private-source requirement; return it to Private before proprietary additions. No visibility change or workspace remote. The HP replay test used the ZIP, not a Git checkout. |
| Requirements | [Master specification](../MasterSpecification.md), preserved separately from provisional design choices |
| Current practical task | Follow the manual [Stage 1 checklist](../Testing/DevelopmentChecklist.md). Confirm the scope of a one-time read-only diagnostic for the exact Standard MT5 demo before running anything. The proposed ongoing recording is blocked. Keep the eight rows partial; no orders, automated collection or hosting purchase. Offline Replay remains synthetic and loopback only. |

## Decisions and scope

| Record | Status | Decision |
|---|---|---|
| D-001 | Required | Native MQL5 EA is the only trading component. Python/FastAPI, React/Vite and SQLite form the local dashboard stack, with private GitHub and independently configurable dashboard/Telegram/MT5 push. |
| D-002 | Required | Exactly EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD, XAUUSD; all monitored, one selected for new EA entries; preserve management of existing and supported manual positions. Retail hedging with opposite-position permission required. |
| D-003 | Required | Preserve 10% per-position calculated risk, 40% aggregate risk, 70% margin, 40% daily peak-equity drawdown, +1,500% target from daily starting equity, Exness server-midnight reset, approx. five default positions, no separate lifetime shutdown. Maintain one year of detailed ticks and archive older data. |
| D-004 | Stage 1 only | Start with one Standard demo, read-only, no order path. It is an integration sample, not a live account selection. Leave the demo's MT5 Algo Trading switch off for setup. |
| D-005 | Required / design pending | Broker-side protective SL, no widening and manual authorisation after restart. Dashboard Off affects entries, not protection. Never treat a disconnected command as applied. Exact emergency policy still needs approval before order-capable operation. |
| D-006 | Provisional | First prove deterministic/statistical baselines and a loopback dashboard with bounded local mailbox. Delay ML and remote access until permission, utility, data and security requirements are evidenced. Maintain rollback and do not let model or intensity override safety. |
| D-007 | Deployment gate | Use only documented, permitted broker workflows. Applicable terms must be clarified before automated Exness collection or broker-capable tests. No stale-price/latency arbitrage or exploitation; hold ambiguous features offline. |
| D-008 | User-directed sequencing | Move a fixture-only web UI slice ahead of Windows MT5 setup. Broker rules, risk limits, auth and trading acceptance gates do not change. No real controls or private data in the hosted preview. |
| D-009 | Early web design | Serve the fixtures UI and versioned, read-only status from a single origin. Treat API availability and MT5 connectivity separately. Defer authentication, SQLite, any inbox/outbox protocol and actual trading features. |
| D-010 | Approved early web work | Build password + TOTP in an isolated, test-only lab. Keep v0.2 and its browser preferences intact. Expire lab identities; no production accounts, database, broker link or order path. |
| D-011 | Test-only compatibility | When the hosted preview does not return a setup cookie, offer a separate, opt-in tab-memory transport. Both factors and role checks remain mandatory; no change to the cookie flow, local-only lab or regular dashboard. |
| D-012 | Hosted preview default | Make tab-only sign-in the sole hosted UI path; select the profile in the served HTML and do not use the browser hostname to decide. Keep loopback cookie auth and all factor, expiry and origin checks. |
| D-013 | Approved, implemented | Deliver one immutable, reconciled account/position fixture over a same-origin read-only GET. Make delivery freshness distinct from status reachability and the fictional snapshot date. Failure without a verified sample shows no numbers or position count. Keep scenario tests browser-local and preserve the Access Lab, all broker/EA gates and locked live entries. |
| D-014 | Approved, verified locally | Save only bundled synthetic samples in a separate versioned SQLite store. Verify original values after a process restart and after restore. Keep lab copies out of Git and the hosted previews; no storage endpoint, credentials or broker connection. |
| D-015 | Approved, implemented | Show saved examples in a separate read-only Sample History service. Serve only a dedicated SQLite copy matched to the bundled synthetic examples; no fixture fallback, database downloads, writers, or production identities. |
| D-016 | User reaffirmed | Keep a private GitHub copy of clean source and release history. Test at lowest cost: current Arena preview for browser feedback, existing PC for durable SQLite testing, free disposable remote demo only if needed. Do not buy hosting or expose private data. |
| D-017 | Approved, sandbox verified | Offer one opt-in localhost workspace with separate **Sample History** and **Trade history**. Reuse the two already saved examples, no seed or write route. Preserve the standalone builds and keep MT5 disconnected. |
| D-018 | Approved offline only, tested | Build synthetic tests for exact profile-scoped symbol mappings and lot sizes at the 10%/40%/70% limits while fresh quotes and broker terms remain pending. Do not reuse actual demo properties as executable defaults or add a native order path. |
| D-019 | Offline development only, sandbox verified | Run seeded synthetic replay on the laptop/PC before any data feed is available. Keep the one-position baseline, stop and risk model in a separate offline package; use a dedicated loopback-only archive. The hosted preview has no archive access. Preserve the EA's exclusive trading ownership, user risk settings and all broker gates. Verify development before the private source update. |

## Offline Replay · v0.8

The [verification report](../Testing/OfflineReplayChecks.md) records the model, generated scenarios, guard tests and the two-run Uvicorn restart/backup check. The browser inspects the actual calculation, with visible gaps and explained sizing/spread decisions. Local mode saves only explicitly requested deterministic runs to a dedicated archive; Arena mode is stateless. The [Windows guide](../Installation/OfflineReplayWindows.md) covers setup, first run, restore and the private GitHub update. Existing Sample History and its timestamps are unchanged. This milestone intentionally leaves broker execution, account mode, true tick validation and persisted native trading protection unimplemented.

### Windows operator verification

The HP run used a separate extraction of `UltraShortTermTradingSystem-OfflineReplay-0.8.zip` (release commit `2ff16c5946b5aee30b4c21a2ea528953644f2086`). Windows `Get-FileHash -Algorithm SHA256` matched `b12c9aece1e6fd65333825cd9ba1ee3b12f247e5e75b328b9e999a39522e643d` before extraction. These are operator observations and supplied PowerShell output, not a second Arena test or a Windows Git checkout verification.

- **Host:** `winver` showed Windows 11, version 22H2, build `22621.4317`; edition not reported. [Microsoft release history](https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information) identifies KB5044285. The 22H2 servicing periods for [Home/Pro](https://learn.microsoft.com/en-us/lifecycle/products/windows-11-home-and-pro) and [Enterprise/Education](https://learn.microsoft.com/en-us/lifecycle/products/windows-11-enterprise-and-education) have ended. Use this host for temporary offline checks only, not continuous trading. Earlier Windows 10/MT5 observations are separate; the replay does not explain static quotes or validate the PC/broker clock.
- **Tools and setup:** `py` was initially not recognized. PowerShell found no Python Install Manager MSIX for the account, and opening the MSIX produced “cannot open app packages.” The official standalone x64 installer succeeded: `py -3.13 --version` → `Python 3.13.17`. It is the last 3.13 release with a Windows installer, not the latest 3.13 security source release. After the Node.js LTS MSI, `node --version; npm.cmd --version` → `v24.22.3` / `11.19.1`. The operator reported completing `Setup-Tickframe-Replay.cmd` and opening the replay via `Start-Tickframe-Replay.cmd` at `http://127.0.0.1:5184/`. Git and VS Code were not needed for this run.

All replay results below are synthetic EURUSD at seed 42 and $1,000 starting equity, not performance or broker evidence.

| Check | Windows operator result |
|---|---|
| Mixed session | Matched $1,116.58 ending equity, 10 closed trades, 5.48% modeled max drawdown, and +$116.58 net after $38.46 modeled fees. |
| Wide spread | Not confirmed on the HP. The Arena result (0 closed, 32 spread rejections) is a reference only for Windows. |
| Feed gap | Confirmed 337 observed of 360 scheduled seconds, 23 missing, and no quote/equity mark at the selected second in the gap. |
| Explicit save and duplicate | First save reported “Run saved to SQLite on this PC.” Duplicate kept one Feed gap row and `2026-12-02 · 16:39:08 UTC` as displayed by the PC, separate from the fixed synthetic tape start. |
| Restart | After stopping and starting the service without setup or reseeding, one Feed gap run reopened with the same settings, $1,110.30 ending equity and the original saved time. |
| Closed-file backup and restore | With the app stopped, the original and dated backup had the same SHA-256. The original was moved to a separate preservation folder and the verified copy restored without overwrite. The restored file also matched `4e8614f86cf1e281d68b51c196b5bdbaccf7e3613afeb548bd5f102856ed906d` before reopening. After launch, the one Feed gap row reopened with the same settings, $1,110.30 ending equity and original saved time. |

No MT5 link, orders, broker data or funds were used. The archive and its backup stay on the PC and out of source control. This confirms only the reported local replay checks; no native, broker, production dashboard or deployment gate is passed.

## Offline symbol and lot-size checks · v0.1

The [test report](../Testing/OfflineSymbolSizingChecks.md) records 23 Python tests and 11 golden boundary vectors. One canonical symbol can map to different, explicit exact names in two synthetic accounts; missing/ambiguous names or execution labels are rejected. The harness validates a floored candidate only with hypothetical costs for that exact size and refuses even the minimum if a modeled cap is exceeded. It is not an EA, broker-domain probe, or replacement for native regression tests. The Standard demo display observed by the operator is separate, remains provisional, and is not input to this suite.

## Local Workspace · v0.7

The [workspace checks](../Testing/LocalWorkspaceChecks.md) verified same-origin read-only navigation and both saved examples across a loopback restart, without changing the SQLite digest. Overview's delivery status and Sample History's **Available / Empty / Unavailable** states are independent. The simulated closed-trade ledger and existing previews were kept separate. **Main files:** `Backend/app/local_workspace.py`, `Backend/tests/test_local_workspace.py`, `Frontend/LocalWorkspace/` and `Frontend/playwright.local.config.js`. No changes to broker gates or operational controls.

## Sample History · v0.6

The [independent history preview](../Testing/SampleHistoryChecks.md) shows both saved records, newest first, from a dedicated verified copy of the v0.5 restored database. Selection is local and the only API action is a GET. Missing or unapproved data produce **Unavailable**, distinct from a verified empty store. The v0.4 dashboard and v0.3.2 Access Lab are unchanged. Automated tests passed. The operator confirmed the older example displayed **Equity $2,486.72**, completing the hosted selection check.

The operator reported a verified private source restore and a successful Windows loopback restart with both snapshots, no second seed. See the [hosting and backup plan](../Installation/HostingAndGitHub.md) for the separate source and runtime recovery scopes. No paid hosting is in use.

## SQLite sample storage lab · v0.5

The offline lab commits two validated account/position snapshots as one transaction. Closing and reopening in a new process preserved both records exactly; re-seeding inserted zero duplicates. A consistent SQLite backup restored both records while the original was offline. A missing, unknown or invalid store returns an error instead of fixture defaults. See the [storage report](../Testing/SQLiteStorageChecks.md) for observed results and limits.

**Main files:** `Backend/app/database/{sample_store.py,fixtures/sample_restart_v1.json}`, `Backend/app/sample_storage_lab.py`, and `Backend/tests/test_sample_storage.py`. There is no production telemetry schema, user store, public route, or dashboard integration. The v0.4 dashboard and v0.3.2 Access Lab runtimes are unchanged.

## Sample dashboard · v0.4

`GET /api/v1/sample-snapshot` provides the source for Overview account metrics, the open-position views and details, and Analytics’ Account snapshot. The example charts, watchlist, history and decisions remain bundled. There are no writes or broker dependencies. The **Delivery test** can represent normal, delayed or failed reads without a global change. The [contract](../../Backend/README.md#sample-snapshot-contract-v1) records window, validation and reply handling; the [verification handoff](../Testing/WebSampleChecks.md) records automated evidence and the operator’s confirmations of all three states in their hosted preview: **Stale** with amounts, **Unavailable** with dashes, then **Fresh** with sample amounts restored.

**Main files:** `Backend/app/{main.py,api/sample_snapshot.py,services/sample_snapshot.py,services/fixtures/sample_snapshot_v1.json}`, `Frontend/src/{services/sample-api.js,hooks/useSampleFeed.js,components/SampleFeed.jsx}`, the consuming dashboard views, and the Python, Node and Chromium tests. The v0.3.2 Access Lab service and policies, original master specification and EA scaffold are unchanged.

## Access Lab hosted default · v0.3.2

**Files updated:** `Backend/app/auth_lab.py`, `Backend/tests/test_auth_lab.py`, `Frontend/AuthLab/index.html`, `Frontend/AuthLab/src/{AuthLab.jsx,lab.css}`, `Frontend/AuthLab/tests/lab.spec.js`, `README.md`, `Backend/AuthLab.md`, `Documentation/UserGuide/AccessLab.md`, `Documentation/Testing/AuthLabChecks.md` and this record. No EA, risk, regular dashboard or lab authentication policy changes.

The second operator report still said the setup cookie was unavailable. The source of that repeated path is not confirmed. The new hosted form never calls the cookie transport; the server specifies its profile in the HTML and the build is on a fresh preview origin. The [v0.3.2 test results](../Testing/AuthLabChecks.md#hosted-default-patch--v032) were obtained locally. The operator subsequently confirmed successful sign-in and sign-out in the hosted lab.

## Access Lab cookie compatibility · v0.3.1

**Evidence:** the user reached account creation in Arena but received “This browser did not keep the test setup cookie.” The server could not confirm a cookie; the exact browser/proxy cause is unverified. Do not require the user to loosen browser protections.

**Runtime files changed:** `Backend/app/{auth_lab.py,api/lab_auth.py,security/lab.py}` and `Frontend/AuthLab/src/{AuthLab.jsx,auth-api.js,lab.css}`. **Tests updated:** `Backend/tests/test_auth_lab.py` and `Frontend/AuthLab/tests/lab.spec.js`. **Docs updated:** `README.md`, `Backend/AuthLab.md`, `Documentation/UserGuide/AccessLab.md`, `Documentation/Testing/AuthLabChecks.md`, and this record. The previous v0.3 tag and source archive remain unchanged.

The new opt-in hosted transport keeps opaque expiring handles in the current page’s memory; no need to modify cookie settings. A password challenge still cannot open the workspace. See the [patch verification](../Testing/AuthLabChecks.md#cookie-compatibility-patch--v031) and [user retry](../UserGuide/AccessLab.md#if-something-doesnt-look-right). The operator still reported a cookie error after this release; see v0.3.2 above.

## Access Lab milestone · v0.3

**Files created:** `Backend/app/auth_lab.py`, `Backend/app/api/lab_auth.py`, `Backend/app/security/{__init__,lab}.py`, `Backend/requirements-auth*.txt`, `Backend/tests/test_auth_lab.py`, `Backend/AuthLab.md`, `Frontend/AuthLab/{index.html,vite.config.js,src/,tests/lab.spec.js}`, `Frontend/playwright.auth.config.js`, `Documentation/UserGuide/AccessLab.md`, and `Documentation/Testing/AuthLabChecks.md`.

**Files updated:** root `README.md`, `Backend/README.md`, `Frontend/{README.md,package.json}`, `Documentation/Architecture/SystemDesign.md`, `Documentation/Testing/DevelopmentChecklist.md`, and this record. Existing v0.2 runtime code, master specification, MQL5 scaffold and hard risk settings are unchanged.

`app.auth_lab` serves only the dedicated UI and auth routes; `app.security.lab` verifies factors and manages one short-lived session per synthetic identity. Neither application mounts broker/web command surfaces. Workspace history is only per-test-account and in memory. See the [QA handoff](../Testing/AuthLabChecks.md) for build, test, session, origin and mobile evidence. The first hosted operator check hit a setup-cookie error; see v0.3.1 above. Never use broker or personal credentials.

## Web status milestone · v0.2

**Files created:** `Backend/app/__init__.py`, `Backend/app/api/{__init__,status}.py`, `Backend/app/main.py`, `Backend/requirements*.txt`, `Backend/tests/test_status.py`, `Frontend/src/services/status-api.js`, `Frontend/src/hooks/usePreviewStatus.js`, `Frontend/src/components/WebStatus.jsx`, `Frontend/tests/status-api.test.js`, and `Documentation/Testing/WebStatusChecks.md`.

**Files updated:** `Backend/README.md`, both front-end package metadata files, `Frontend/README.md`, `Frontend/src/{App.jsx,styles.css}`, `Frontend/src/components/Portfolio.jsx`, `Frontend/src/pages/Views.jsx`, `Frontend/playwright.config.js`, `Frontend/tests/dashboard.spec.js`, root `README.md`, this record, the design and development checklist. The master specification and native EA scaffold remain unchanged.

The status service answers `GET /api/v1/status`. The polling hook updates the Web API badge independently of the mock market data; no preference path calls the API. User browser checks and automated build/API/UI results are recorded in the [web status report](../Testing/WebStatusChecks.md). No broker or credential flow exists. The operator confirmed **Web API → Online** in the hosted preview. MT5 remains unconfigured.

## Web preview milestone

| Files created | Purpose |
|---|---|
| `Frontend/index.html`, `package.json`, `package-lock.json`, `vite.config.js`, `public/tickframe.svg` | App shell, pinned project packages, preview server configuration and vector brand asset (all within `Frontend/`). |
| `Frontend/src/main.jsx`, `App.jsx`, `styles.css` | React entry, navigation and browser-only state, responsive styles (all within `Frontend/src/`). |
| `Frontend/src/components/{ui,Shell,Charts,Portfolio,Dialogs}.jsx`, `src/pages/Views.jsx` | Shared UI, sidebar/header, chart, broker-disabled overview, position/notification drawers and workspace views. |
| `Frontend/src/services/preview-model.js`, `src/assets/fonts/` | Synthetic data, checked preferences, export and local licensed fonts. |
| `Frontend/playwright.config.js`, `tests/preview-model.test.js`, `tests/dashboard.spec.js` | Reproducible fixture/validation and browser tests (all within `Frontend/`). |
| `Documentation/Testing/WebPreviewChecks.md` | Actual test outcomes and what is not implemented. |

**Files updated:** root `README.md`, `Frontend/README.md`, `.gitignore`, `.gitattributes`, `Documentation/Architecture/SystemDesign.md`, `Documentation/Testing/DevelopmentChecklist.md` and this record. The master specification, EA and Backend are unchanged. Empty `.gitkeep` files remain as folder markers where needed. `git ls-files` lists exact tracked paths.

The shell routes to components and views, which use the fixture model; all edits are browser-local, not broker commands. Build and behaviour passed the checks in the [web verification report](../Testing/WebPreviewChecks.md). No backend, EA or cross-browser production acceptance is implied.

## Stage 1 files

| File or group | Purpose |
|---|---|
| `README.md` | Start here, package status and directory map. |
| `Documentation/MasterSpecification.md` | Supplied master requirements, for future traceability. |
| `Documentation/FeasibilityReport.md` | Official evidence vs unknowns, contract inventory, broker compliance, costs and risk. |
| `Documentation/Architecture/SystemDesign.md` | Module boundaries, trading/management/control paths, risk, security, storage. |
| `Documentation/Installation/WindowsSetup.md` | Beginner instructions, expected results and troubleshooting; local Git and remote steps when ready. |
| `Documentation/Testing/DevelopmentChecklist.md` | Current gate, ten-stage roadmap, boundary tests and demo benchmark protocol. |
| `Documentation/Testing/DemoSymbolInventory.csv` | Blank eight-symbol worksheet; no account data. |
| `Documentation/Decisions/ProjectRecord.md` | This version, decisions, evidence, open issues and next work. |
| `EA/README.md`, `Backend/README.md`, `Frontend/README.md` | Identify the intended integration points; nested directories with `.gitkeep` are placeholders. |
| `Configuration/README.md`, `Backups/README.md`, `Research/README.md` | What belongs in Git vs. local only. |
| `.gitignore`, `.gitattributes` | Private/generated-file exclusions and cross-platform text conventions. |

The setup guide leads into the checklist. The checklist obtains the account evidence identified by the feasibility report. The design and later source conform to the requirements and maintain change records here.

## Evidence and open issues

- **Repository checks (workspace):** validated the 25 master requirement sections, eight blank canonical inventory rows, 15 relative Markdown links/anchors, staged whitespace, and exclusion of sample private/generated paths. The release process also checks archive integrity and clones the Git bundle as a clean checkout. These are packaging checks, not MT5 tests.
- **Not run:** Native MetaEditor compilation, verified hedging/FIFO flags, full account-specific symbol verification, calendar freshness, native EA tests, broker backtests, account benchmarks or independent review. Windows GUI checks and the earlier read-only demo/MetaEditor observations are operator-reported; they are not Arena tests. No independent production security review has run.
- **Stage 1 blockers:** all eight account-specific rows remain partial; fresh quotes, server time/session/calendar and exact capabilities/costs are unverified. Reported terminal execution/mode differ from relayed broker guidance, and FIFO remains unknown. Reconcile the exact demo and server before treating separate opposite positions as verified. No live account or deposit is needed.
- **Broker-use gate (D-007):** The relayed follow-up gave a narrow affirmative answer for a one-time investor-access diagnostic. Confirm its display-only scope and applicability to the exact demo before running it. The answer on recurring quote/specification recording and private retention was contradictory and ended with an explicit refusal. Treat that workflow as blocked; no collector, automated archive, or alternative collection route based on this reply. Calendar permissions and order-capable testing remain unapproved. No requirement changes and no diagnostic or broker test run.
- **Later approval:** exact emergency actions (including unprotected manual positions), cash-flow/missing-midnight handling and any material changes to trading behavior before orders. Other unknowns include retention footprint, execution and signal thresholds, data quality, and whether any broker/account/instrument combination supports viable net performance at $10.

## Next and independent review

The v0.7 Windows build, browser view and service restart were reported; unchanged save time and both rows after restart were not separately confirmed for v0.7. The v0.8 Windows replay evidence above is separate. Keep private source backup separate from runtime data. Resume Stage 1 at the written broker clarification and remaining manual symbol/account/clock/calendar checks. No native probe, collector or order-capable activity until applicable permissions and safety gates are satisfied. Stage 6 remains open: secure identities/config storage, recovery, permissions and independent deployment review require later work. No broker data or engine command path is enabled.

Retain `UltraShortTermTradingSystem-WebSampleHistory-0.6.zip` and the prior clean archives and Git tags. For independent review, share the tracked `Frontend/` and `Backend/` files (including dependency manifests, tests, assets and READMEs) plus `Documentation/` and root repository files, or the portable Git bundle. Ignore `dist/`, `.venv/`, `node_modules/`, and generated test output. No native trading source exists yet. Do not share credentials, personal or broker data, private support correspondence, or runtime database contents. The archive is not evidence of an independent review.
