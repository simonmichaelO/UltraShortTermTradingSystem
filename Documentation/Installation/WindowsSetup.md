# Windows setup — Stage 1

**For a new Windows PC.** Do not repeat Task 1 on the HP that already passed it. Before using a different PC, check `winver`, the system date/time and whether Windows is still serviced. This is manual demo setup only: no order, funding, EA run or enabling Algo Trading. The web and mobile terminals are not substitutes for MT5 desktop or its compiler.

## Task 1 — Connect the existing Standard MT5 demo in investor mode

1. **Find the existing account.** In the Exness Personal Area, open **Trading → Demo** (or **My Accounts → Demo**). Find the exact **Standard · Demo · MT5** card used for this project. Note its login and exact server privately. If the card is missing, stop; do not create a replacement account. [Account and server details](https://get.exness.help/hc/en-us/articles/360012578619)
2. **Use the separate read-only password.** If it has already been set, use it; otherwise use **Set read-only access** on that exact demo card. Do not use the trading password. Do not send either password, the login number or a full account screenshot. [Exness read-only access](https://get.exness.help/hc/en-us/articles/360013671420)
3. **Open MT5 desktop.** If absent, install it from the [official Exness MT5 desktop guide](https://get.exness.help/hc/en-us/articles/360011514572-MT5-Trading-guide-Desktop). Cancel any first-launch account creation wizard. If this PC already manages real positions, leave that installation and its settings alone; use a dedicated demo installation.
4. **Sign in read-only.** Go to **File → Login to Trade Account** and enter the existing demo login, exact server and **read-only** password. Only if that server is not listed, use **File → Open an Account** to find **Exness Technologies Ltd**, then return to the login dialog and select the exact server. Do not finish account creation or choose another server. If the server is still missing or authorisation fails, stop and retain only the sanitized error text.
5. **Verify without trading.** Keep **Algo Trading** off in the demo terminal. Press **Ctrl+T → Journal** and confirm the investor-mode message (`trading has been disabled - investor mode`), not just a greyed-out button. Press **Ctrl+M** for **Market Watch** and check whether quotes advance when the symbol's session is open. Press **F4** to open MetaEditor if you need the compiler; do not run a script. [Investor-mode check](https://get.exness.help/hc/en-us/articles/360009143992)

**Stop after this setup check.** Authorisation and moving quotes do not establish full symbol specifications, opposite-position permissions, or reliable sessions. The user's HP check is already recorded; there is no repeat login or transcription task for the ten-symbol planning change.

## Next in Stage 1 — read-only verification after Task 1

We will work through this separately. In MT5, **Help → About** shows the build. Find instruments by opening **Market Watch**, right-click **Symbols**, search for the canonical names from the current worksheet, and double-click the correct account-specific symbol to show it. Right-click each row → **Specification**. Record published versus observed values in a private copy of the [blank worksheet](../Testing/DemoSymbolInventory.csv); enter “not shown” where a property is absent. In Market Watch's context menu, show the **Time** column, compare several fresh quote times with UTC, and confirm the documented midnight boundary later. Open **View → Toolbox → Calendar** to check visibility and recent events; UI visibility does not prove programmatic freshness. [1](https://www.metatrader5.com/en/terminal/help/trading/market_watch) [1](https://www.mql5.com/en/book/advanced/calendar)

Check the applicable agreement through the Personal Area footer and the [feasibility report](../FeasibilityReport.md#compliance-gate-not-all-automation-is-equivalent). Use any read-only native account probe only after the relevant data access is confirmed. The probe will show whether the account is truly hedging and permits opposite positions without sending a trade; never infer this from the account nickname. Keep notes and broker data private.

## Git and the starter package — after the demo check

**Git** saves versions of project files on your PC; **GitHub** is an optional-at-setup, planned private remote copy for collaboration and recovery. A private remote is not a place to put credentials, broker exports or backups.

1. Save the starter ZIP in **Downloads**. In File Explorer, right-click it → **Extract All…**. Use the suggested folder or choose `Downloads\USTS-Stage1`. The extracted folder contains a plain project copy and `UltraShortTermTradingSystem-stage1.bundle`; the bundle carries the initial Git history. You can already open the plain project's `README.md` in a text editor.
2. Download **Git for Windows** from [git-scm.com](https://git-scm.com/install/windows). Choose the installer for your system under **Settings → System → About → System type** (normally x64). Open it, accept defaults including the Windows command-line support and Git Credential Manager, then click **Install → Finish**. Open a **new** PowerShell from Start and type `git --version`. Success shows `git version ...`. If it says not recognized, reopen PowerShell or rerun the installer and enable Git on the command line. PowerShell is where you type commands; paste one line at a time and press Enter.
3. In File Explorer, right-click the folder that contains the `.bundle` and choose **Open in Terminal** if offered. Otherwise open PowerShell, type `cd ` (including the space), then the quoted full path to that folder, and press Enter. `Get-ChildItem -Name` should list the bundle. Type these commands to make a working copy, leaving the extracted backup alone:

   ```powershell
   New-Item -ItemType Directory -Force -Path "$HOME\TradingProjects"
   git clone --branch main .\UltraShortTermTradingSystem-stage1.bundle "$HOME\TradingProjects\UltraShortTermTradingSystem"
   Set-Location "$HOME\TradingProjects\UltraShortTermTradingSystem"
   git status --short --branch
   git log -1 --oneline
   ```

   Success shows branch `main` and the initial Stage 1 commit; no changed files are expected. If Git says the destination exists, do not delete anything; choose a new empty destination and use the same path for `Set-Location`.
4. When ready to create the remote, sign in at [github.com](https://github.com/), enable account two-factor authentication, then **+ → New repository**. Name it `UltraShortTermTradingSystem`, choose **Private**, and leave GitHub's options to initialize README, `.gitignore` and license unchecked. Click **Create repository** and copy its **HTTPS** URL. In the working copy type `git remote set-url origin ` followed by the exact URL you copied from GitHub; the clone already has an `origin` that currently points at the local bundle. Run `git remote -v` to verify the destination, then `git push -u origin main`. If prompted, sign in using Git Credential Manager in your browser; never put a token in the URL or paste it in chat. Confirm on GitHub that the repository is labelled **Private** and the tracked docs are visible. Nothing has been published remotely by this package.

## Other tools we will use — not required today

| Tool | Purpose and when |
|---|---|
| MT5 desktop, MetaEditor, Strategy Tester | Included in the desktop install. MetaEditor turns `.mq5` source into a runnable `.ex5`; later we will open the exact files and compile with **F7**, and record the compile result before attaching anything. Strategy Tester replays historical data. [2](https://www.metatrader5.com/en/terminal/help/algotrading/autotrading) |
| PowerShell, File Explorer, web browser | Included on Windows or preinstalled. Run commands, manage the folder, use the dashboard locally. |
| [Python for Windows](https://www.python.org/downloads/windows/) | Needed for research/tooling when introduced, and for FastAPI later. We'll pin a supported version and use a project `.venv` so dependencies stay isolated. |
| [Node.js LTS](https://nodejs.org/en/download) and npm | Later, for React + Vite. npm is the package manager shipped with Node. We'll pin a supported version and the dependency lock file at dashboard build time. |
| SQLite | Included via Python's `sqlite3` library for the initial database; no separate database server first. |
| [VS Code](https://code.visualstudio.com/download) (optional) | Editor for Python, React and Markdown. Use MetaEditor for native MT5 builds. |
| MT5 mobile, authenticator app and Telegram | Later for push, dashboard two-factor and bot notifications. No bot token or 2FA setup is needed for the broker setup task. |
