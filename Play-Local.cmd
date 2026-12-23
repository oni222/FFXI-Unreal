@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Play-Local.ps1"
if errorlevel 1 pause
