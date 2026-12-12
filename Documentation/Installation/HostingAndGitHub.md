# Private GitHub backup and low-cost testing

**Keep the private GitHub repository for versioned source, Arena for standalone browser feedback, and the existing PC for persistent SQLite tests.** Do not buy hosting for this stage. A Git push does not copy runtime data or deploy a web service.

| Option | Best use | Cost and limits |
|---|---|---|
| **Existing Arena previews** | Review the simulated dashboard, Access Lab, or standalone Sample History without a local install. | No new hosting account needed. Treat the sandbox as temporary, not an always-on service or an off-machine data backup. |
| **Local PC, loopback only — recommended** | Use [one Tickframe workspace](LocalWorkspaceWindows.md) with saved Sample History. Test persistence, restart and backup restore on the machine that already holds the SQLite file. | No cloud-hosting fee with the existing PC; normal device/power costs still apply. The app is reachable only on that PC while it is running. No port forwarding or public tunnel. |
| **Render Free, only if a disposable public demo becomes necessary** | A reproducible demo containing only approved synthetic fixtures. Not provisioned. The loopback workspace is not for this deployment. | Free within plan limits. A free service can spin down after 15 idle minutes and loses local SQLite changes on restart, redeploy or spin-down; it cannot attach a persistent disk. Without a payment method, quota exhaustion can suspend services or pause builds. Review current terms before choosing. [1](https://render.com/docs/free) [2](https://render.com/docs/faq) |

A private source repository does **not** make a deployed website private. Never publish broker records, passwords, SQLite backups, Access Lab identities or trading controls. GitHub Free supports private repositories. [1](https://docs.github.com/en/get-started/learning-about-github/githubs-plans) GitHub Pages serves static sites, not FastAPI with SQLite; do not make the repo public to try it. [2](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) A hosted web service is not a Windows/MT5 terminal.

## Before the next source update

**Resumed and completed 2026-12-10 at the owner's request.** The D-044 closure commit `d3d097f` was shipped as a verified source-only Git bundle (`tickframe-backup-d044-closure.bundle`, SHA-256 `0f7be0f70b4e836a3b00a644b683dddf3c4577effbd249a08ccac5c85587ac06`, 2,325,504 bytes) and the operator pushed it on Windows by cloning the bundle and running a normal fast-forward (`2ff16c5..d3d097f main -> main`) to the existing Private repository. No force-push, no credentials in chat. The earlier D-029 bundle is superseded by this one. One deliberate exception to the LocalData exclusion was owner-approved for this transfer: the eighteen synthetic walkthrough HTML files under `LocalData/Offline*`, the digest manifest and the project overview page are force-added; databases, sample archives, zips and everything else under `LocalData/` remain ignored. Future transfers continue on request without a fresh unpause.

The [living project record](../Decisions/ProjectRecord.md) records that the repository was publicly readable at the last audit. The owner has since confirmed the existing repository is **Private**. Arena did not access the private repository or independently verify the setting. Recheck the badge before any later push; if it is Public again, stop.

The D-029 handoff is a **source-only Git bundle**, not a release. Use it to restore a fresh checkout or, when transferring to the existing Private repository, update `main` only with a normal fast-forward. Check the bundle checksum and commit first, and use a temporary checkout so the original checkout and any runtime data stay untouched. Do not upload the bundle as a file into the repo, force-push, repeat a release-tag update, or provide credentials in chat. The handoff card issued with the bundle gives the exact guarded transfer. No MT5, MetaEditor, or replay setup is needed.

## Current release: Offline Replay v0.8

The [Windows run card](OfflineReplayWindows.md) defines the isolated local run, restart check and the [exact bundle and push sequence](OfflineReplayWindows.md#for-the-private-source-backup-after-the-local-check). The portal preview has no save/list API, and the PC uses a new replay store rather than the old Sample History file. The release ZIP and bundle are source-only. Windows save/restart/restore was operator-confirmed; the last GitHub audit matched `main` and `offline-replay-v0.8` to `2ff16c5`. Those are earlier checks, not a request to repeat the push. The separate [Offline Workbench](../Testing/OfflineWorkbenchChecks.md) has no new release or push.

## Verified source checkpoint

The operator reported the repository is **Private**, pushed `main` and nine release tags from Windows, and restored `d55f065` and the nine tags into a clean `$HOME\Tickframe-restore` clone. This verified the v0.6 **source** backup. The v0.6 SQLite test separately passed on the working PC. No remote is configured in this workspace; no new hosting has been deployed or purchased.

Keep the v0.6 ZIP as a recovery copy. The new **WebLocalWorkspace 0.7** ZIP and its Git bundle include clean tracked source and the milestone history, including `web-local-workspace-v0.7`. The operator reported building and starting v0.7 on Windows and pushing `1aba03f` and `web-local-workspace-v0.7` to the existing private origin. The SQLite save-time comparison after restart was not separately reported. The [offline test slice](../Testing/OfflineSymbolSizingChecks.md) is a new source-only checkpoint; its backup is separate. The packages exclude `.venv`, `node_modules`, generated builds, `LocalData`, SQLite files, credentials and backups.

## Update the existing private source backup after the local check

Keep these as the v0.7 transfer instructions; the reported push does not need to be repeated.

1. Complete the [v0.7 Windows check](LocalWorkspaceWindows.md) in `$HOME\Tickframe`. Keep `LocalData` and database backups out of Git; do not create another repo or copy the database into the clone's tracked paths.
2. On the Windows PC, verify the repository still shows **Private** in your own browser and your local working copy is clean at `web-local-workspace-v0.7`. Check `git remote -v` locally against that exact private URL. Never paste an authentication URL, token, recovery code or password into chat.
3. From `$HOME\Tickframe`, push only after verifying the destination. Use normal, not forced, updates:

   ```powershell
   git push origin main
   git push origin web-local-workspace-v0.7
   ```

4. Confirm the new `main` and `web-local-workspace-v0.7` tag in GitHub. A clean clone into a **separate** folder can verify source restore again. Never use a clean clone as a replacement for the working copy holding SQLite. Keep the ZIP and separately verified data backups; they serve different purposes.

Running v0.7 locally does not require pushing, reinstalling MT5, a broker login, or advancing Stage 1 or Stage 6.
