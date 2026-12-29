param([ValidateRange(1,299)][int]$Zone=42,
      [string]$Archive='C:\HorizonXI\Game\SquareEnix\FINAL FANTASY XI\all files.zip')
. "$PSScriptRoot\Engine.ps1"
$zones=Get-Content -Raw "$PSScriptRoot\Content\Python\zones.json" | ConvertFrom-Json
if (!$zones."$Zone") { throw "No supplied terrain for zone $Zone" }
$folder="$PSScriptRoot\Saved\ZoneCache\$Zone"
if (!(Test-Path "$folder\ready.json") -or !(Test-Path "$folder\City.obj")) {
    & $python "$PSScriptRoot\Tools\zones.py" $Archive --zone $Zone
    if ($LASTEXITCODE) { throw "Zone $Zone export failed" }
}
$previous=$env:RILL_WORLD
try {
    $env:RILL_WORLD="$Zone"
    & $editor $project /Game/Sandy/SouthernSanDoria -game -windowed -nop4
    if ($LASTEXITCODE) { throw "Preview failed for zone $Zone" }
} finally { $env:RILL_WORLD=$previous }
