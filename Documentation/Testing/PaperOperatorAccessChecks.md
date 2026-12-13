# Integrated local operator access for the Paper workbench

## What is delivered — and what is not

An opt-in, persistent **single-operator access profile** now protects the actual Paper API/workspace/archive and dashboard. It is not another disconnected login lab. Password, authenticator verification, cookie session, CSRF protection, fresh verification before enabling Paper, access history and revocation run ahead of native Paper operations.

**This is not the production authenticated MT5 bridge, remote deployment approval or completion of the full trading system.** No real operator/broker credential was created, requested or supplied in the sandbox. Automated tests use explicitly disposable fixture credentials in temporary private directories. The hosted preview intentionally remains **PUBLIC FICTION PREVIEW**, with no operator login configured, no account data and no broker capability. Do not interpret that public preview as an authenticated deployment.

No owner action is needed for these tests. Keep Algo Trading off; existing native/demo gates are unchanged.

## Integrated access boundary

`create_paper_app(..., access=...)` enables the profile; the CLI requires all three local options `--access-db`, `--access-key`, `--access-origin`, a loopback bind and a durable workspace. Partial configuration refuses startup instead of falling back to anonymous access. Missing/damaged security files, key mismatch, unknown schema, private-file violations and an existing security writer refuse access/startup. A configured store is never replaced with an empty one.

The existing explicit no-credential public-fiction profile remains available and is prominently labelled in the UI. This is a distinct profile, not an exception path from a failed secured profile.

All Paper config, evaluation, workspace list/create/read/commands/journal, archive list/save/read and access-history endpoints require a valid session in secured mode. Static login assets and access-status/password/challenge endpoints are intentionally public within the configured origin. There is **no HTTP enrollment, default operator, password reset or role-escalation endpoint**. One locally provisioned operator has access to the single local dataset namespace; multi-user/tenant isolation is not claimed.

| Control | Implemented behavior |
|---|---|
| Password | Argon2id, 32 MiB / 3 iterations / 1 lane, bounded 16–128-character passphrase. Unknown username and incorrect password have the same refusal. Expensive verification is serialized by the bounded SQLite write transaction. |
| Authenticator | Six-digit TOTP with ±1 time-step tolerance; password alone creates only a short-lived challenge. A durable consumed-step floor prevents same-step reuse across concurrent requests, re-verification and restart. Five bad attempts invalidate a challenge. |
| At-rest secret | Authenticator encrypted with standard `cryptography` AES-GCM, random 96-bit nonce, username/schema-bound associated data and a separate random 256-bit owner-only key file. Password, plaintext authenticator, session token and CSRF token are not stored as plaintext in the database. This is not custom encryption. |
| Session | Random 256-bit cookie token, only its digest in SQLite, 30-minute absolute / 15-minute idle expiry. Authentication state is server-side. Startup revokes all prior sessions/challenges; password/encrypted authenticator/consumed-step floor persist. |
| Cookie | HttpOnly, SameSite Strict, host-only/path `/`; HTTPS uses Secure and `__Host-` prefix. The explicit HTTP profile is permitted only for literal `127.0.0.1`, exact origin/host and loopback peer. Forwarded headers alone cannot bypass the app's peer/origin checks. |
| Origin | One configured scheme/host/port, no credentials/path/query/fragment. Host/scheme are pinned; every mutation requires exactly the same Origin. Cross-origin status/credential requests also refuse. No permissive CORS. |
| CSRF | Session-derived HMAC-SHA256 CSRF value, returned only to the authenticated same-origin UI; required on every authenticated mutation. Wrong, missing, duplicate or non-ASCII values refuse before a workspace mutation. The session cookie itself never appears in JavaScript/API JSON. |
| Fresh verification | Explicit `mode: 1` requests require authenticator verification within the last 120 seconds. Stale verification returns 428 **before workspace application**. Re-verification does not execute/retry any command. |
| Off / management | A still-valid session can request Off and inspect/manage the synthetic workspace without fresh two-factor verification. Access-audit capacity blocks new enables, not Off. Existing native-source position protection is not made dependent on login, dashboard or fresh-verification success. |
| Rate/capacity | Persisted password / code / re-verification budgets; 32 outstanding challenges, 8 active sessions, 2,048 retained access audit events. No active session/audit record is silently evicted to admit a new one. |
| Revocation | Logout deletes server-side session state, not just a browser cookie. When the audit is full, revocation and Off still work; logout reports explicitly that no additional security audit row could be retained. No false audit claim or automatic truncation. |
| Clock | A security-clock reading behind its persisted floor blocks access while it remains behind; it cannot extend a session by moving time backwards. This is separate from the supplied broker-day clock. |
| Storage | POSIX private directory and owner-only regular files, no-follow key open, exact key length, exact schema, SQLite FULL synchronous transactions and single-writer lease. Windows ACL/storage behavior is deliberately refused/unvalidated, not guessed. |

The cryptographic dependency is pinned in `Backend/requirements-paper-access.txt` and included by the developer auth-test requirements. The final regression used `cryptography==51.0.1`. A package version is not a security certification; dependency monitoring/review remains operational work.

## Requested vs applied state through authentication changes

The browser checks the access profile before mounting the Paper app or requesting a workspace. An access outage/invalid profile does not fabricate an anonymous fallback. Credentials, challenges and CSRF are memory-only; the session is in an HttpOnly cookie. Existing browser storage still contains only synthetic workspace identity and the exact pending workspace request.

A 401 hides/unmounts workspace controls. Signing in again reads the durable workspace and retained pending bytes; it never automatically resends an entry command. A 428 preserves the current snapshot, request ID/payload and blocked pending-command state while showing fresh verification. Successful verification leaves that request untouched until the operator explicitly chooses **Retry exact request**. Its original revision/idempotency key still governs commit/duplicate refusal.

Logout/expiry revoke API access, **not** broker exposure or Paper mode. They do not prove an in-flight request never applied, cancel already-authorized work, flatten positions or replace native protection. A request authorized before revocation may already be in progress; exact workspace receipts/revision checks and reconciliation remain necessary. Cross-database instantaneous revocation/commit and production native authorization are not claimed.

Historical/stateless evaluation inputs containing `mode: 1` also require fresh verification in secured mode. Active-workspace Off commands do not require that freshness. Archive replay remains inspection rather than restored entry authority.

## Local provisioning boundary

`Backend/app/security/provision_paper_access.py` is a source-only local interactive helper, not a new owner task. It requires an interactive terminal, no password arguments or piped input, a new private directory **outside source repositories**, matching passphrases and the POSIX profile. It creates no broker capability. The local enrollment URI is a secret, displayed only for local authenticator setup; it must never be copied into chat, logs, screenshots or Git. Existing directories are not overwritten or repaired automatically. Source-control ignores cover the fixed local key/database names as defense in depth, not a substitute for keeping secrets outside the repository.

Do **not** provision a real operator in the sandbox or run this on the owner's PC as part of the current tests. Windows support, recovery and deployment evidence are still outstanding.

## Executed evidence

| Check | Result |
|---|---|
| New access API/storage/native-workspace integration tests | **38 passed** |
| Compiling/executable Python security mutations | **9/9 detected** |
| Full Backend tests | **465 passed**, two dependency deprecation warnings |
| Offline units / protected scaffold guards | **986 in 23 suites / 5 passed** |
| Script checkers | **19 passed** |
| Paper JavaScript unit tests | **21 passed** |
| Chromium flows | **14 existing + 2 day + 3 access = 19 passed** |
| Frontend production build | **Passed** |
| Prior native checks | Day **77/11**, execution **137/12**, research **163/13**, core **64/8** assertions/mutations retained |
| Prior workspace mutations | **8/8 retained** |

Cases cover unauthenticated endpoint denial, password-not-session, OTP challenge/replay/expiry, origin/host/CSRF/cookie/Authorization refusal, rate limits, absolute/idle/session revocation, security clock rollback, encrypted secret/key mismatch/corruption/private-file checks, security-store disappearance without recreation, single-writer refusal, audit-full Off/logout behavior, fresh-enable denial before commit and exact replay after verification. Browser flows use the real native kernel and durable workspace, not mocked success. Desktop operator-history and mobile refusal screenshots were inspected. First provisioning tests caught the installed OTP library's keyword-only enrollment API; the call was corrected before all final checks passed.

The nine altered Python modules compile and execute before failing assertions: password bypass, OTP bypass/reuse, session expiry, stale entry verification, stored boot context, logout revocation, rate limiting and backward security-clock handling. Syntax/runtime setup failures do not count as detection.

The browser-only disposable fixture defines its test-clock endpoint only in `Backend/tests/serve_paper_access_browser.py`, binds loopback and is never imported by the actual app/CLI. No test clock or fixture credential is configured in the running public preview or provisioned secured entry point.

Developer reproduction in the provisioned Linux environment, from repository root:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

```sh
npm --prefix Frontend run test:paper
```

```sh
npm --prefix Frontend run build:paper
```

```sh
npm --prefix Frontend run test:paper-browser
```

No owner command or credential is needed. This is Linux/browser/portable-source evidence, not Windows/MT5 or external TLS/tunnel validation.

## Preservation and actual preview

All **22 prior native `.mqh` files plus the protected scaffold** are byte-exact against `7f21568`. All **18 frozen deliverable digests passed**. **536 relative README/Documentation Markdown file links resolved, zero broken**; whitespace checks passed. No native kernel/source changed in this increment: the actual preview uses the same `paper-kernel-day-final` digest, so no new source mismatch/freeze was introduced. The service was restarted against the same SQLite archives/workspaces and smoke-tested.

At the smoke check **six** workspaces were retained: **one compatible workspace** recovered Off/deselected and **five earlier frozen workspaces** remained preserved/frozen. Nothing was migrated, overwritten, deleted or silently resent. The hosted access-status response explicitly reports `public_fiction`, no configured operator, and the new banner makes that boundary visible.

## Still required before production

- Native authenticated command/telemetry bridge with independent sequence/context/trusted floors; HTTP login does not authenticate an EA mailbox.
- Windows ACL/key custody/storage/crash consistency; backup, encrypted restore, key rotation and recovery procedures; recovery codes/2FA replacement, identity lifecycle and broader roles.
- Independent authenticated audit/anti-rollback protection and retention. Private-file SQLite hashes/floors do **not** resist a malicious same-owner filesystem rollback or compromised OS. Database+key disclosure defeats at-rest secrecy.
- External TLS/private-network deployment approval, hardening, vulnerability review, rate-limit/denial-of-service/performance testing and operational monitoring. HTTPS ASGI tests and loopback browser tests are not real TLS/tunnel evidence.
- Complete production native lifecycle/execution/protection/day/cash-flow reconciliation, qualified intelligence, packaging and staged native/demo/readiness evidence.

The full project is unfinished; no stage is signed off. No terminal/account read, collector/probe, order/broker send, `.ex5` execution, real funding, purchase, migration, deployment or GitHub push occurred. No risk ceiling, cash-flow policy, emergency procedure, T0–T2/T7, D-007 or G1/G2/G3 changed.

## Subsequent storage-continuity correction in the working app

The [Paper storage report](PaperStorageContinuityChecks.md) supersedes prior storage implementation
and regression totals. Runtime `mode=rw`, retained file/lease descriptors, exact schema checks,
per-process committed registry/inventory references and explicit connection closure now protect both
workspace and archive. Archive now excludes another writer and never repairs an existing schema.
Missing database beside a retained writer witness refuses startup; runtime faults and uncertain
commit freeze the affected store. No migration/reset/restore endpoint or trusted cold-rollback claim.

Storage status is inside the same access boundary. The dashboard preserves last state/exact pending
bytes; mobile reload sends no command and does not create a blank/stateless replacement. Final totals:
**528 Backend / 986 offline / 5 scaffold guards / 20 scripts / 25 Paper JS / 20 browser / build passed**,
with two dependency warnings. Same native kernel and six retained datasets preserved (one compatible
Off/deselected, five prior frozen). No new owner task, risk change, native/demo approval or GitHub push.
