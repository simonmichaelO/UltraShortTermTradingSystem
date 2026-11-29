# Run Tickframe Offline Replay v0.8 on Windows

**For the new PC:** this is the first end-to-end **simulation** release. It runs on the PC, needs no MT5 installation or market feed, and saves only generated replay runs. Setup downloads software once; the app works without internet afterward. No credentials, paid hosting, real-money controls or broker connection are needed.

## 1. Get the release onto the PC

- **New PC, just want to try it:** save **`UltraShortTermTradingSystem-OfflineReplay-0.8.zip`** in Downloads. In File Explorer, right-click it → **Extract All…**. Use a local folder that is not synchronized to a cloud drive. Open the extracted **`UltraShortTermTradingSystem`** folder; it contains `Setup-Tickframe-Replay.cmd`. Keep the `.bundle` beside that folder for the private backup. You can run from the extracted source without Git.
- **Existing Tickframe Git clone, or want to push from the new PC later:** follow the [bundle transfer instructions](#for-the-private-source-backup-after-the-local-check). Do not unzip over an existing clone. Your existing `LocalData`, Sample History, and v0.7 build are not the replay archive.
- **If GitHub already has this release:** you can instead use a clean clone of the existing private repository after confirming the tag `offline-replay-v0.8` is present. A Git clone does not contain your saved runs.

## 2. Install and start

1. Install **Python 3.13** from the [official Windows download](https://www.python.org/downloads/windows/). Use the Python Install Manager or an installer that provides `py`. For the manager, open **PowerShell** from Start and run `py install 3.13` if Python 3.13 isn't installed yet. In a *new* PowerShell, `py -3.13 --version` should print `Python 3.13.x`.
2. Install a current **Node.js LTS** from [nodejs.org](https://nodejs.org/en/download) (22.12+ recommended; choose the Windows installer for your device architecture, usually x64). Keep npm and PATH enabled. After installation, `node --version` and `npm.cmd --version` should work in a new PowerShell.
3. In the project folder, double-click **`Setup-Tickframe-Replay.cmd`**. Wait for **Setup complete**. It installs an isolated Python environment under `LocalData\OfflineReplay\.venv` and builds `Frontend\OfflineReplay\dist`. It does not create a database or edit the older dashboard builds. Re-run it after a source update, not each time you use the app.
4. Double-click **`Start-Tickframe-Replay.cmd`**. When the window says Uvicorn is running, open **[http://127.0.0.1:5184/](http://127.0.0.1:5184/)** in current Edge or Chrome, on this PC. Leave the window open. To stop, press **Ctrl+C** in it. If asked to terminate the batch job, enter **Y**.

`127.0.0.1` is this PC's loopback address. Do **not** bind this local app to `0.0.0.0`, expose it through a proxy, use a tunnel, or forward its port. It is not an authenticated multi-user service. The separate Arena preview cannot read or write saved runs.

## 3. Check your installation

1. The page should say **Local only**, **Synthetic data**, and **Simulation only**. With the default **EURUSD · Mixed session · Seed 42 · $1,000.00**, verify ending equity **$1,116.58**, **10** closed trades, and **5.48%** modeled drawdown. These are fixture fingerprints, not performance expectations.
2. Choose **Wide spread** → **Run replay**. Expect **0** closed trades; **Decisions** should show **32** spread rejections. Choose **Feed gap** → **Run replay**, then **Coverage**. Expect **337 observed** and **23 missing**. Move the slider into the shaded gap; it should show no quote or equity mark.
3. Click **Save run** once on the Feed gap result. Go to **Saved runs** and note the save time. **Open run** should restore the exact result, with the save time shown separately from the synthetic tape start. Clicking **Save run** again should keep one row and the original save time.
4. Stop the service, then double-click **Start** again. Go directly to **Saved runs** and reopen the row. Check the same save time, settings and ending equity. No setup, seed, or archive import is needed for this restart.

### Where your runs live

`LocalData\OfflineReplay\replay-runs.sqlite3` exists only after the first explicit save. Running a replay or visiting Saved runs does not write it. `LocalData` is ignored by Git. The archive holds up to 100 distinct runs; it never evicts them. Avoid running multiple local instances against the same file.

To make a backup, **stop the app** and confirm no instance is using the archive and no `replay-runs.sqlite3-journal`, `-wal` or `-shm` sidecars remain. Copy `replay-runs.sqlite3` to a dated folder outside the source tree; compare `Get-FileHash` for the original and the copy. Keep both until you have reopened the copy and checked the rows. Do not copy the `.venv` to a new PC. To restore, stop the app, first move the current file to a separate backup folder, then copy the verified file into `LocalData\OfflineReplay` **as** `replay-runs.sqlite3`. Don't overwrite an existing file. Open **Saved runs** after restart. To start a second archive when full, move the closed original file to a backup folder; a new file appears on the next Save. If the UI says **Archive unavailable**, don't delete the file or its sidecars; keep it intact and check the path, permissions or backup.

| If this happens | What to do |
|---|---|
| `py`, `node` or `npm.cmd` not found | Complete the official installation, then open a new PowerShell. PowerShell's script policy need not change. |
| Setup stopped downloading packages | Check internet access, then run Setup again in the same source folder. Do not install a broker terminal to fix a package error. |
| The browser cannot connect | Check the Start window. Use the exact `http` loopback URL on the same PC, not `https`, another device or an Arena URL. |
| 5184 is already in use | If your own replay server is already running, use its tab. Otherwise use the alternate loopback port below. Don't stop an unrelated app. |
| Save unavailable in Arena | Expected. The preview has no local archive routes. Start the Windows app and generate the same settings there. |

If needed, start on **5185** from a PowerShell opened in the project folder:

```powershell
Remove-Item Env:TICKFRAME_REPLAY_DB -ErrorAction SilentlyContinue
Set-Location -LiteralPath '.\Backend' -ErrorAction Stop
& '..\LocalData\OfflineReplay\.venv\Scripts\python.exe' -m uvicorn app.offline_replay:from_environment --factory --host 127.0.0.1 --port 5185 --workers 1 --no-proxy-headers --no-access-log
```

Open `http://127.0.0.1:5185/` instead. This uses the same archive; run only one instance at a time.

## For the private source backup after the local check

The release ZIP contains **`UltraShortTermTradingSystem-offline-replay-v0.8.bundle`**, a portable Git history, plus an extracted-source folder layout. The bundle is not a push. Use Git for Windows and open **Windows PowerShell** from Start. Don't share a GitHub password, token, recovery code or private data.

**Existing clone** at `$HOME\Tickframe` — keep that folder. Place the `.bundle` **file** (not the folder) directly in Downloads, or edit `$bundle` below. This block fast-forwards only if it is safe and does not contact GitHub:

```powershell
& {
    $bundle = Join-Path $HOME 'Downloads\UltraShortTermTradingSystem-offline-replay-v0.8.bundle'
    if (-not (Test-Path -LiteralPath $bundle -PathType Leaf)) { throw "Bundle file not found: $bundle" }
    Set-Location -LiteralPath "$HOME\Tickframe" -ErrorAction Stop
    if ((git branch --show-current) -ne 'main' -or (git status --porcelain)) {
        throw 'Expected a clean main. Do not reset or overwrite files.'
    }
    git bundle verify "$bundle"
    if ($LASTEXITCODE -ne 0) { throw 'Bundle verification failed.' }
    git fetch --no-tags "$bundle" refs/heads/main
    if ($LASTEXITCODE -ne 0) { throw 'Release fetch failed.' }
    $tip = git rev-parse --verify FETCH_HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Bundle main could not be resolved.' }
    git fetch --no-tags "$bundle" refs/tags/offline-replay-v0.8:refs/tags/offline-replay-v0.8 refs/tags/offline-symbol-sizing-v0.1:refs/tags/offline-symbol-sizing-v0.1
    if ($LASTEXITCODE -ne 0) { throw 'Tag fetch failed. Do not force-update a tag.' }
    $tagTip = git rev-parse --verify 'refs/tags/offline-replay-v0.8^{commit}'
    if ($LASTEXITCODE -ne 0 -or $tip -ne $tagTip) { throw 'Bundle main and release tag differ.' }
    git merge --ff-only $tip
    if ($LASTEXITCODE -ne 0) { throw 'A fast-forward was not possible. Stop; do not force anything.' }
    if ((git rev-parse HEAD) -ne $tagTip) { throw 'This checkout is not at the verified release.' }
    git status --short --branch
}
```

**Fresh PC with no `$HOME\Tickframe`** — use the same download location and clone the **file**. This makes a separate checkout; it does not affect the extracted source or the old PC:

```powershell
$bundle = Join-Path $HOME 'Downloads\UltraShortTermTradingSystem-offline-replay-v0.8.bundle'
if (-not (Test-Path -LiteralPath $bundle -PathType Leaf)) { throw "Bundle file not found: $bundle" }
if (Test-Path -LiteralPath "$HOME\Tickframe") { throw 'This folder exists. Use the existing-clone instructions.' }
git clone --branch main "$bundle" "$HOME\Tickframe"
if ($LASTEXITCODE -ne 0) { throw 'Clone failed.' }
Set-Location -LiteralPath "$HOME\Tickframe" -ErrorAction Stop
git describe --tags --exact-match HEAD
```

Expect `offline-replay-v0.8`. Before pushing, complete the [local check](#3-check-your-installation) in the clone. Confirm the existing repository is still **Private** in your signed-in browser. In PowerShell, inspect `git remote -v` locally; don't paste credential-bearing output here. For a fresh **bundle** clone only, the `origin` path is the bundle; rename that local remote and add the already existing private repository as `origin`:

```powershell
git remote rename origin release-source
git remote add origin https://github.com/simonmichaelO/UltraShortTermTradingSystem.git
```

If your clone already has that private GitHub `origin`, skip the rename and add. If `origin` points anywhere else, stop and confirm the destination; don't replace an unknown remote. Then, from `$HOME\Tickframe`, do the normal, non-forced push. It uploads this release and the prior offline-sizing tag (both are in the bundle):

```powershell
& {
    Set-Location -LiteralPath "$HOME\Tickframe" -ErrorAction Stop
    if ((git branch --show-current) -ne 'main' -or (git status --porcelain)) {
        throw 'Expected a clean main. Stop here.'
    }
    $release = git rev-parse --verify 'refs/tags/offline-replay-v0.8^{commit}'
    if ($LASTEXITCODE -ne 0 -or (git rev-parse HEAD) -ne $release) { throw 'Not at offline-replay-v0.8.' }
    $pushURLs = @(git remote get-url --push --all origin)
    if ($LASTEXITCODE -ne 0 -or $pushURLs.Count -ne 1 -or
        $pushURLs[0] -cne 'https://github.com/simonmichaelO/UltraShortTermTradingSystem.git') {
        throw 'Unexpected origin push destination. Stop and check the private repository.'
    }
    git push --atomic --set-upstream origin main refs/tags/offline-replay-v0.8 refs/tags/offline-symbol-sizing-v0.1
    if ($LASTEXITCODE -ne 0) { throw 'Source backup did not complete. Do not force a push.' }
}
```

Confirm `main` and `offline-replay-v0.8` in GitHub. If Git refuses the update, stop rather than forcing it; the private repo may have commits not in this bundle. A push backs up source only. It does not install the app, copy the SQLite file, or enable an EA.
