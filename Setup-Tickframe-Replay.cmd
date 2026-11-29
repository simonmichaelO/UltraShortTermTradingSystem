@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || goto failed
set "REPLAY_ENV=%~dp0LocalData\OfflineReplay\.venv"
set "REPLAY_PY=%REPLAY_ENV%\Scripts\python.exe"

echo Setting up Tickframe Offline Replay v0.8. First setup needs internet.
where.exe py >nul 2>&1 || goto python_missing
py -3.13 --version || goto python_missing
where.exe node >nul 2>&1 || goto node_missing
where.exe npm.cmd >nul 2>&1 || goto node_missing
node -e "const [major,minor]=process.versions.node.split('.').map(Number); process.exit(major===20 ? Number(minor<19) : major===22 ? Number(minor<12) : Number(major<22));" || goto node_missing

if not exist "%REPLAY_PY%" (
    py -3.13 -m venv "%REPLAY_ENV%"
    if errorlevel 1 goto failed
)
"%REPLAY_PY%" -c "import sqlite3, sys; assert sys.version_info[:2] == (3, 13) and sqlite3.sqlite_version_info >= (3, 37, 0)" || goto failed
"%REPLAY_PY%" -m pip install --disable-pip-version-check -r "%~dp0Backend\requirements.txt" || goto failed
"%REPLAY_PY%" -m pip check || goto failed

pushd "%~dp0Frontend" || goto failed
call npm.cmd ci --no-audit --no-fund
if errorlevel 1 (
    popd
    goto failed
)
call npm.cmd run build:replay
if errorlevel 1 (
    popd
    goto failed
)
popd

echo.
echo Setup complete. Open Start-Tickframe-Replay.cmd next.
echo Setup does not create or seed a run archive.
pause
exit /b 0

:python_missing
echo Python 3.13 was not found. Install it using the Offline Replay Windows guide.
goto failed
:node_missing
echo Supported Node.js with npm was not found. Install a current LTS release using the guide.
goto failed
:failed
echo.
echo Setup stopped. Read the first error above before trying again.
pause
exit /b 1
