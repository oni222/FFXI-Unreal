@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Observe-NPCs.ps1"
if errorlevel 1 pause
