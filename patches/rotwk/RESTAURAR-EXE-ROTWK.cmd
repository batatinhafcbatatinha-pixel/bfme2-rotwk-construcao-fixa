@echo off
setlocal DisableDelayedExpansion
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0RotWK-Fixes.ps1" -Restore
set "result=%errorlevel%"
pause
exit /b %result%
