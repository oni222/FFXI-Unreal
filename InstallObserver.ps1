param([Parameter(Mandatory)][string]$ServerRoot,[ValidateRange(1,65535)][int]$Zone=230)
$ErrorActionPreference='Stop'
$modules=Join-Path (Resolve-Path $ServerRoot).Path 'modules'
$init=Join-Path $modules 'init.txt'
$file=Join-Path $modules 'rill.lua'
if (!(Test-Path -LiteralPath $init) -or !(Test-Path -LiteralPath "$modules/module_utils.lua")) { throw 'Expected an AirSkyBoat source root with modules/init.txt and modules/module_utils.lua.' }
$body=(Get-Content -Raw "$PSScriptRoot/Server/rill.lua").Replace('local zoneId = 230',"local zoneId = $Zone")
if (Test-Path -LiteralPath $file) {
    if ([IO.File]::ReadAllText($file) -ne $body) { throw "Existing $file differs. No changes made." }
} else { [IO.File]::WriteAllText($file,$body) }
if (!(Select-String -LiteralPath $init -Pattern '^\s*rill\.lua\s*(#.*)?$' -Quiet)) {
    [IO.File]::AppendAllText($init,"`nrill.lua`n")
}
Write-Output "Rill observer configured for zone $Zone. Restart the map server from $ServerRoot."
