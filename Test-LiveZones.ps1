[CmdletBinding()]
param([int[]]$Zones, [int[]]$CheckEnemies, [string]$EnemyName, [switch]$Walk)

. "$PSScriptRoot\Engine.ps1"
$previousTour = $env:RILL_TOUR
$previousPreset = $env:RILL_PRESET
$previousPopulation = $env:RILL_TEST_POPULATION
$previousName = $env:RILL_TEST_ENEMY_NAME
$previousWalk = $env:RILL_TEST_WALK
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
    if ($EnemyName -and !$CheckEnemies) { throw 'Specify -CheckEnemies when requesting a named enemy.' }
    foreach ($id in $CheckEnemies) {
        if ($id -notin $Zones) { throw "Include zone $id in -Zones to check its enemies." }
    }
    & "$PSScriptRoot\Server\Start.ps1"
    $env:RILL_TEST_WALK = [int]$Walk.IsPresent
    $env:RILL_TEST_ENEMY_NAME = $EnemyName
    $env:RILL_TEST_POPULATION = $CheckEnemies -join ' '
    $env:RILL_TOUR = $Zones -join ' '
    $env:RILL_PRESET = 'ultra'
    $logs = New-Item -ItemType Directory -Force -Path Saved/LiveLogs
    $log = Join-Path $logs.FullName ("Tour-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
    Write-Host "Testing $($Zones.Count) destinations. Log at $log"
    & $python -u Server/check.py $editor $project --travel --world 2>&1 | Out-File -LiteralPath $log -Encoding utf8
    $gameStatus = $LASTEXITCODE
    $checks=@()
    if ($Walk) { $checks+='--require-walk' }
    if ($CheckEnemies) { $checks+='--require-enemies'; $checks+=$CheckEnemies }
    & $python Tools/check_live.py $log --expect @Zones @checks
    if ($LASTEXITCODE -or $gameStatus) { throw "See $log and the zone report printed above" }
} finally {
    $env:RILL_TEST_WALK = $previousWalk
    $env:RILL_TEST_ENEMY_NAME = $previousName
    $env:RILL_TOUR = $previousTour
    $env:RILL_PRESET = $previousPreset
    $env:RILL_TEST_POPULATION = $previousPopulation
    Pop-Location
}
