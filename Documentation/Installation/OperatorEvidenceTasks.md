# Operator evidence tasks · Windows PC

**Issued at the owner's request at the D-044 closure, after the agent-executable programme was closed. These are the tasks your PC can perform that this sandbox never can: observing the real demo terminal, the real broker terms and the real account, and compiling the native skeleton on Windows. They are ordered by risk, each states its own gate, its exact steps, what to capture and where to put it, and what happens to the evidence afterwards. Nothing here is a condition of the delivered offline work being complete; the offline evidence stands on its own.**

## Universal rules for every task below

- **Algo Trading stays off** (Tools → Options → Expert Advisors → disable automated trading) for the whole session, exactly as in the original read-only login.
- **No order of any kind is placed** — including "just to check" offsetting or test orders. Not in T1–T6, and not later until the Stage 5 gate in this document says otherwise.
- **No probe, no collector, no script that talks to the terminal or the broker** runs until task T4 records that the applicable terms permit it. Until then, observation is by eye and screenshot only.
- **Never run a compiled `.ex5`.** Compiling (T7) is allowed once unlocked; executing is not, per the standing project rule.
- **Sanitise every capture:** hide or crop the account number, login, server address and any personal name before it enters the repository. The terminal build number, symbol names, figures and timestamps are what matter.
- **Record date, terminal version/build, result and the sanitised evidence** for each completed task, per the development checklist's convention, in one Markdown summary per session under `Documentation/Evidence/Stage1/` (naming: `YYYYMMDD-<task>-<n>.png` for captures, `YYYYMMDD-<task>.md` for the summary).
- Advertised versus observed: a figure read from the terminal is **OBSERVED**; a figure only found on a website or in an email is **advertised** and must be labelled as such in `source_or_note`. Only OBSERVED values fill the inventory.

## T0 · Independent reproduction on your PC — no MT5, no network, zero risk

Proves the delivered evidence reproduces on your machine, not only in the agent sandbox.

1. Copy the repository to your PC (the tracked `Frontend/`, `Backend/`, `EA/`, `Documentation/` and root files, per the sharing rules in the ProjectRecord — no credentials, no runtime database contents).
2. Install Python 3.13 from python.org. Nothing else is needed for the offline suites; the Backend tests additionally need `python -m pip install -r Backend/requirements-auth-test.txt`.
3. Verify the eighteen deliverables, Git Bash: `sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256` → expect 18/18 `OK`. PowerShell equivalent:
   `Get-Content LocalData\DELIVERABLE-DIGESTS.sha256 | % { $h,$p = $_ -split '  '; if ((Get-FileHash -Algorithm SHA256 $p).Hash.ToLower() -ne $h) { "MISMATCH $p" } else { "OK $p" } }`
4. Run the offline suites, Git Bash: `for d in EA/Tests/Offline*/; do PYTHONPATH=Backend python -B -m unittest discover -s "$d" -q; done` → expect 986 tests, no failures (two directories report zero tests; they are the C++ check harnesses — run those three scripts directly, same command style).
5. Double-click any of the eighteen files under `LocalData/Offline*/`. They are standalone: no server, no install, no network. Step through a few facts with the arrow keys.
6. Paste the console output into `Documentation/Evidence/Stage1/<date>-T0.md`.

**Pass:** 18/18 digests OK, 986 tests green, pages render. **Then I:** nothing changes — this task certifies the handoff on your hardware.

## T1 · Server clock and offset — read-only

Feeds the Stage 1 server-offset item. The terminal is opened read-only with Algo Trading off.

1. Help → About: record MT5 version and build (the original login reported 5.00 build 6316; record what you see now).
2. At one instant, record the terminal's clock (bottom-right) and UTC from an independent source (e.g. a phone on network time). Compute the offset in minutes; note whether it is whole hours.
3. Screenshot with the terminal clock visible, cropped of account details.
4. One line in the session summary: `server_time=… utc_time=… offset_minutes=… build=…`.

**Pass:** a paired timestamp and a computed offset. **Then I:** fold the observed offset into a new observed-evidence fixture beside the specification week's modelled one (the synthetic offset stays synthetic; the observed one is labelled OBSERVED).

## T2 · The ten account-specific specifications — read-only

Fills the four-column gap in `Documentation/Testing/DemoSymbolInventory.csv` (all rows currently `PENDING`).

For each of the ten canonical symbols already listed in that CSV: Market Watch → right-click the symbol → **Specification**, screenshot, then transcribe into the row: `status=OBSERVED`, `observation_utc`, `actual_symbol` (the exact name the terminal shows, character for character), `min_lot`, `lot_step`, `max_lot`, `contract_size`, `digits`, `point_size`, `tick_size`, `tick_value_in_account_currency`, `stop_level_points`, `freeze_level_points`, `trade_mode`, `execution_mode`, `filling_modes`, `expiry_modes`, `trade_sessions_server_time` if shown, one `spread_sample_points` at that moment, `commission_per_lot_per_side` if shown, `currency`, and `source_or_note` naming the screenshot. A field the Specification dialog does not show is recorded as `MISSING` with the screenshot that proves its absence — absence is a result, not a failure. Leave `projected_min_margin_account_currency` blank; I compute it offline from your observed figures with the sizing reducer and compare against any margin figure the terminal shows.

**Gate:** none beyond read-only. **Pass:** ten rows OBSERVED with timestamps, or explicit MISSING per field. **Then I:** an observed-evidence slice that re-walks the specification week's rules against your real figures, and the checklist's first box can move.

## T3 · BTCUSD / ETHUSD availability and weekend sessions — read-only, explicitly no probe

The checklist forbids any order or automated probe for this check; screenshots on two days are the whole method.

1. On a weekday and again on a Saturday: is the symbol present in Market Watch and streaming? Screenshot with the clock visible.
2. Specification → record `trade_mode` and the quote/trade sessions per day; note any maintenance window the dialog names.
3. Record the exact account names as shown.

**Pass:** per symbol, weekday and weekend availability, sessions and restrictions — or an explicit "not available on this account/entity", which is also a complete answer. **Then I:** the crypto weekend feasibility review gains its account-proof half.

## T4 · Broker entity and the terms for collection and demo order tests — desk work, no terminal

Read the client agreement and public terms; record, per workflow: the legal entity, regulator and jurisdiction; whether **automated collection or recording of quote/specification data** is permitted, and under what conditions; whether **demo order testing** is permitted; and for each, pass / fail / explicitly unavailable, quoting the clause.

**Gate consequence (standing, from D-007/D-021):** until this task records permission, no collector, no automated archive and no alternative collection route exists or may be built, and the one-time investor-access diagnostic stays on hold. A contradictory or absent answer keeps those blocked; that is a valid outcome of this task.

**Then I:** nothing automated is built either way; the recorded answer decides whether Phase 3's bounded tick capture may ever be issued.

## T5 · Hedging mode and opposite-position permission — read-only, no offsetting order

1. Screenshot the account properties that state the accounting mode (hedging versus netting) — Navigator → account properties, or the terminal title where it shows the mode.
2. Record where the opposite-position permission is stated: account properties, client agreement clause, or an explicit support answer. **Do not place an offsetting order to test it** — the checklist forbids that specifically.

**Pass:** mode plus a cited source for the permission. **Then I:** the safety-gate week's scope gate gains its observed input.

## T6 · Midnight-reset evidence, kept separate from commercial swap — read-only history viewing

1. From each Specification, record the swap long/short figures (commercial rollover).
2. Within ±5 minutes of the broker-server midnight (using T1's offset), view the read-only History tab and note whether any rollover/swap entries appear, with their server timestamps. Screenshot, cropped.
3. Keep this in its own file: midnight-reset evidence is recorded separately from commercial swap values, per the checklist.

**Gate:** viewing history only; no orders, no export tooling. **Then I:** the specification week's midnight model gains an observed anchor.

## Phase 2 · unlocked by T0–T2 landing

## T7 · MetaEditor compile of the native skeleton — compile only, never run

1. On Windows, open the native skeleton source in MetaEditor and press F7.
2. Retain the build log and the produced `.ex5` in an isolated folder that is **not** in the repository and never attached to the terminal.
3. Send me the build log text (warnings and errors included).

**Gate:** compile only; the `.ex5` is never executed, per the standing rule. **Pass:** a clean compile with retained output, or a logged error list. **Then I:** reconcile the Windows compile against the portable C++ checks and open the Stage 2 row's evidence.

## Phase 3 · not issuable yet, and what unlocks each item

- **Bounded tick capture** — unlocks only when T4 records collection permission *and* the Stage 5 boundary tests are green here. Until then it stays blocked, exactly as recorded since D-007.
- **Guarded demo order tests** — unlock only when the Stage 5 row's boundary and fault tests pass here *and* T4 records demo-order permission *and* T5 has settled the hedging question. No order before all three. The procedure itself is pre-specified and locked in the [guarded demo order test protocol](../Testing/GuardedDemoOrderTestProtocol.md): one symbol, four orders at the observed minimum lot, operator-clicked, end flat, with abort conditions and a field-by-field comparison against the offline reducers. It stays LOCKED until gates G1 (T4 terms), G2 (T5 hedging) and G3 (Stage 5 tests green — already satisfied) are recorded in `Documentation/Evidence/Stage1/`.
- **Real-tick validation (Stage 8), forward demos (Stage 9), the GO/NO-GO (Stage 10)** — unlock only on the outputs of the above; each remains an operator-run stage and none may be signed off by synthetic evidence.

If any task returns "unavailable" or a contradictory answer, record it as such — an explicit unavailability is a complete, usable result and closes the item honestly.

## Working-app storage continuation — no additional owner task

The [Paper storage-continuity checks](../Testing/PaperStorageContinuityChecks.md) were executed on disposable Linux/browser fixtures,
not on the owner's machine or real preview databases. No storage deletion, witness removal, reset,
restore, migration, credential provisioning, terminal access or repeat compile is requested from the
owner. Do not remove database/writer files or use a new path to clear a storage refusal. Production
Windows key/file custody and trusted restore/native-account recovery still require a future approved
procedure; these local tests do not satisfy those gates. Existing evidence tasks/gates stay unchanged.
