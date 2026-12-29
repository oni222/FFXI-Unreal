[CmdletBinding()]
param(
    [ValidateSet('Pair','Group','LAN')][string]$Mode='Pair',
    [string]$LocalAddress,
    [string]$GuestAddress
)
. "$PSScriptRoot\Engine.ps1"
if ($Mode -eq 'LAN' -and (!$LocalAddress -or !$GuestAddress)) {
    throw 'Specify the private IPv4 addresses of the host and guest.'
}
Push-Location $PSScriptRoot
try {
    & "$PSScriptRoot\Server\Start.ps1"
    if ($Mode -eq 'Group') {
        & $python -u Server/test_seat_ssh.py --group
    } elseif ($Mode -eq 'LAN') {
        & $python -u Server/lan_pair.py $editor $project $LocalAddress $GuestAddress
    } else {
        & $python -u Server/lan_pair.py $editor $project
    }
    if ($LASTEXITCODE) { throw "Multiplayer test failed ($Mode)" }
} finally {
    Pop-Location
}
