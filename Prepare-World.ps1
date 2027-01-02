[CmdletBinding()]
param(
    [string]$Archive='C:\HorizonXI\Game\SquareEnix\FINAL FANTASY XI\all files.zip',
    [string]$AbilityReference,
    [int[]]$Zones,
    [switch]$Models,
    [ValidateRange(1,1200)][int]$CommonLimit=240,
    [switch]$SkipTerrain
)
. "$PSScriptRoot\Engine.ps1"
$archivePath=(Resolve-Path -LiteralPath $Archive).Path
if($AbilityReference){$AbilityReference=(Resolve-Path -LiteralPath $AbilityReference).Path}
$previous=$env:RILL_RESIDENT_ZONE
Push-Location $PSScriptRoot
try {
    if(!$SkipTerrain) {
        $selection=@()
        foreach($id in $Zones){$selection+=@('--zone',"$id")}
        & $python Tools/zones.py $archivePath @selection
        if($LASTEXITCODE){throw 'Terrain export failed'}
    }
    & $python Tools/map_pages.py $archivePath
    if($LASTEXITCODE){throw 'Map extraction failed'}
    & $python Tools/ability_help.py $archivePath
    if($LASTEXITCODE){throw 'Action help extraction failed'}
    & $python Tools/export_item_help.py $archivePath
    if($LASTEXITCODE){throw 'Item help extraction failed'}
    & $python Tools/export_icons.py $archivePath --extra
    if($LASTEXITCODE){throw 'Item icon extraction failed'}
    $reference=@()
    if($AbilityReference){$reference=@('--reference',$AbilityReference)}
    if(Test-Path -LiteralPath "$env:LOCALAPPDATA\RillASB\server\scripts\enum\effect.lua") {
        & $python Tools/ability_icons.py $archivePath @reference
        if($LASTEXITCODE){throw 'Action icon extraction failed'}
    } else { Write-Warning 'No AirSkyBoat effect catalog on this PC. Keeping existing action icons.' }
    if($Models) {
        if(!(Test-Path -LiteralPath "$PSScriptRoot\Server\Start.ps1")){throw 'Model import needs a full host checkout.'}
        & "$PSScriptRoot\Server\Start.ps1"
        foreach($scope in '35','0') {
            $env:RILL_RESIDENT_ZONE=$scope
            $selection=if($scope -eq '35'){@('--zone','35','--limit','12')}else{@('--common','--limit',"$CommonLimit")}
            & $python Tools/export_zone_mobs.py $archivePath @selection
            if($LASTEXITCODE){throw "Model export failed for scope $scope"}
            foreach($pass in 'import_npcs','npc_sources','bind_npcs'){
                if($pass -eq 'npc_sources') {
                    & $python Tools/npc_sources.py
                    if($LASTEXITCODE){throw "Source indexing failed for scope $scope"}
                } else {
                    $log="Saved/NPC230/Zone$scope/$pass.log"
                    & $editor $project -run=pythonscript "-script=$PSScriptRoot/Tools/$pass.py" -unattended -nullrhi -nosound -nop4 -stdout -FullStdOutLogOutput *> $log
                    if($LASTEXITCODE -or (Select-String -Quiet -Path $log -Pattern 'BIND_FAIL|NPC_MISSING|LogPython: Error')){throw "See $log"}
                }
            }
        }
        & $python Tools/check_population.py
        if($LASTEXITCODE){throw 'Check Saved/PopulationReport.json'}
    }
} finally {
    $env:RILL_RESIDENT_ZONE=$previous
    Pop-Location
}
