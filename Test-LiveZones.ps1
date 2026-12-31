[CmdletBinding()]
param([int[]]$Zones, [int[]]$CheckEnemies)

. "$PSScriptRoot\Engine.ps1"
$previousTour = $env:RILL_TOUR
$previousPreset = $env:RILL_PRESET
$previousPopulation = $env:RILL_TEST_POPULATION
Push-Location $PSScriptRoot
try {
    $catalog = Get-Content -LiteralPath Content/Python/zones.json -Raw | ConvertFrom-Json
    $ids = $catalog.PSObject.Properties.Name | ForEach-Object { [int]$_ }
    if (!$Zones) { $Zones = $ids }
    foreach ($id in $Zones) {
        if ($id -notin $ids) { throw "Unknown zone $id" }
        if ($id -notin 100,230,231) {
            foreach ($file in 'ready.json','City.obj') {
                if (!(Test-Path -LiteralPath "Saved/ZoneCache/$id/$file" -PathType Leaf)) {
                    throw "Missing $file for zone $id. Run Tools/zones.py with your DAT archive first."
                }
            }
        }
    }
    foreach ($id in $CheckEnemies) {
        if ($id -notin $Zones) { throw "Include zone $id in -Zones to check its enemies." }
    }
    & "$PSScriptRoot\Server\Start.ps1"
    $env:RILL_TEST_POPULATION = $CheckEnemies -join ' '
    $env:RILL_TOUR = $Zones -join ' '
    $env:RILL_PRESET = 'ultra'
    $logs = New-Item -ItemType Directory -Force -Path Saved/LiveLogs
    $log = Join-Path $logs.FullName ("Tour-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
    Write-Host "Testing $($Zones.Count) destinations. Log at $log"
    & $python -u Server/check.py $editor $project --travel --world 2>&1 | Out-File -LiteralPath $log -Encoding utf8
    $gameStatus = $LASTEXITCODE
    & $python Tools/check_live.py $log --expect @Zones
    if ($LASTEXITCODE -or $gameStatus) { throw "See $log and the zone report printed above" }
} finally {
    $env:RILL_TOUR = $previousTour
    $env:RILL_PRESET = $previousPreset
    $env:RILL_TEST_POPULATION = $previousPopulation
    Pop-Location
}
