[CmdletBinding()]
param(
    [ValidateRange(1,299)][int[]]$Zones=@(210,214,199,131,42,219,225,229,278,283,292,295,299,133,189,275,279,287,294,296,297,298,49,42)
)
. "$PSScriptRoot\Engine.ps1"
$native=@{100='West/WestRonfaure';230='Sandy/SouthernSanDoria';231='Northern/NorthernSanDoria'}
if (!$Zones.Count) { throw 'Specify at least one zone.' }
foreach ($id in $Zones) {
    if ($native[$id]) { continue }
    foreach ($name in 'ready.json','City.obj') {
        if (!(Test-Path -LiteralPath "$PSScriptRoot\Saved\ZoneCache\$id\$name")) {
            throw "Missing $name for zone $id. Export the zone with Tools/zones.py first."
        }
    }
}
$map=$native[$Zones[0]]
if (!$map) { $map=$native[230] }
$log="$PSScriptRoot\Saved\ZoneTest.log"
$previous=@($env:RILL_WORLD,$env:RILL_WORLD_SEQUENCE,$env:RILL_WORLD_TEST)
try {
    $env:RILL_WORLD=[string]$Zones[0]
    $env:RILL_WORLD_SEQUENCE=($Zones | Select-Object -Skip 1) -join ' '
    $env:RILL_WORLD_TEST='1'
    & $editor $project "/Game/$map" -game -windowed -ResX=1280 -ResY=720 -unattended -nosound -nop4 "-abslog=$log" "-ExecCmds=t.MaxFPS 30"
    if ($LASTEXITCODE) { throw "Unreal failed. See $log" }
    & $python "$PSScriptRoot\Tools\check_zones.py" $log --expect @Zones
    if ($LASTEXITCODE) { throw 'Inspect Saved/ZoneCheck.json for failed or missing entries.' }
} finally {
    $env:RILL_WORLD,$env:RILL_WORLD_SEQUENCE,$env:RILL_WORLD_TEST=$previous
}
