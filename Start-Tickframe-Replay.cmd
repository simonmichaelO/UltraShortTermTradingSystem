@echo off
setlocal DisableDelayedExpansion
set "REPLAY_PY=%~dp0LocalData\OfflineReplay\.venv\Scripts\python.exe"
if not exist "%REPLAY_PY%" goto setup_required
if not exist "%~dp0Frontend\OfflineReplay\dist\index.html" goto setup_required
pushd "%~dp0Backend" || goto setup_required
rem Use this checkout's archive only. Never inherit a disposable or old DB path.
set "TICKFRAME_REPLAY_DB="
echo Open http://127.0.0.1:5184/ after Uvicorn reports that it is running.
echo Keep this window open. Press Ctrl+C to stop. No MT5 or broker connection is used.
"%REPLAY_PY%" -m uvicorn app.offline_replay:from_environment --factory --host 127.0.0.1 --port 5184 --workers 1 --no-proxy-headers --no-access-log
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%" == "0" (
    echo.
    echo Tickframe stopped with an error. Check the message above. Do not stop another service just to free the port.
    pause
)
exit /b %RESULT%

:setup_required
echo Run Setup-Tickframe-Replay.cmd in this folder first.
pause
exit /b 1
