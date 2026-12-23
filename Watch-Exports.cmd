@echo off
rem From the project folder in PowerShell, run .\Watch-Exports.cmd
pushd "%~dp0" || exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Import.ps1" -Watch
set "result=%errorlevel%"
popd
if not "%result%"=="0" pause
exit /b %result%
