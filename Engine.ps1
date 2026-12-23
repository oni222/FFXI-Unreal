$ErrorActionPreference='Stop'
$root = (Get-ItemProperty 'HKCU:\Software\Epic Games\Unreal Engine\Builds' -ErrorAction SilentlyContinue).'5.9'
if ($env:UE59_ROOT) { $root=$env:UE59_ROOT }
if (!$root) { $root="C:\Program Files\Epic Games\UE_5.9" }
$engine = Join-Path $root Engine
$project = Join-Path $PSScriptRoot Rill.uproject
$python = "$engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
$editor = "$engine\Binaries\Win64\UnrealEditor-Cmd.exe"
