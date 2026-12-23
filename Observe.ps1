param([Parameter(Mandatory)][string]$ServerRoot)
. "$PSScriptRoot\Engine.ps1"
$env:RILL_SNAPSHOT = Join-Path (Resolve-Path $ServerRoot).Path 'rill-state.tsv'
try {
    & "$engine\Binaries\Win64\UnrealEditor.exe" $project /Engine/Maps/Entry -nop4
} finally { Remove-Item Env:RILL_SNAPSHOT }
