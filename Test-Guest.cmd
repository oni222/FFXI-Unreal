@echo off
cd /d "%~dp0"
set "UE=%ProgramFiles%\Epic Games\UE_5.9"
if defined UE59_ROOT set "UE=%UE59_ROOT%"
if not exist "%UE%\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" (
  set /p "UE=Enter the full UE_5.9 directory without quotes: "
)
"%UE%\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" -u Server\lan_guest.py "%UE%\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
pause
