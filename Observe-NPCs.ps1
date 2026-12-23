. "$PSScriptRoot\Engine.ps1"
& "$PSScriptRoot\Server\Start.ps1"
$env:RILL_NPCS="$env:LOCALAPPDATA\RillASB\server\rill-npcs.tsv"
try { & "$engine\Binaries\Win64\UnrealEditor.exe" $project /Engine/Maps/Entry -nop4 }
finally { Remove-Item Env:RILL_NPCS }
