. "$PSScriptRoot\..\Engine.ps1"
$base=Join-Path $env:LOCALAPPDATA 'RillASB'
$server=Join-Path $base 'server'
& $python "$PSScriptRoot\local.py" db
if ($LASTEXITCODE) {throw "Cannot start the local database"}
$network=Get-Content "$server\settings\network.lua" -Raw
if ($network -notmatch 'ZMQ_IP\s*=\s*"127\.0\.0\.1"' -or $network -notmatch 'ENABLE_HTTP\s*=\s*false') {throw "Expected loopback configuration"}
foreach ($name in 'xi_world','xi_connect','xi_search','xi_map') {
    $exe=Join-Path $server "$name.exe"
    if (!(Test-Path $exe)) {throw "Run Server\Setup.ps1 first"}
    $proc=Get-Process -Name $name -ErrorAction SilentlyContinue
    if ($proc -and $proc.Path -ne $exe) {throw "Another $name is running"}
    if (!$proc) {
        Write-Host "Starting $name"
        $proc=Start-Process -FilePath $exe -WorkingDirectory $server -WindowStyle Hidden -RedirectStandardOutput "$base\$name.log" -RedirectStandardError "$base\$name.err" -PassThru
    }
    $limit=(Get-Date).AddMinutes(15)
    do {
        if ($proc.HasExited -or (Get-Date) -gt $limit) {throw "Check $base\$name.log and $base\$name.err"}
        $lines=netstat.exe -ano | Where-Object {$_ -match "\s+$($proc.Id)\s*$" -and $_ -match 'LISTENING|UDP'}
        if ($lines -and ($lines | Where-Object {$_ -notmatch '^\s*(TCP|UDP)\s+127\.0\.0\.1:'})) {
            throw "Unexpected bind for $name"
        }
        if ($name -eq 'xi_map' -and !$lines) { Write-Progress -Activity "Loading AirSkyBoat" -Status ("Starting... " + (Get-Content "$base\xi_map.log" -Tail 1 | Out-String)) }
        if ($lines -and ($name -ne 'xi_map' -or (Select-String -Quiet 'map-server is ready' "$base\xi_map.log"))) {break}
        Start-Sleep -Milliseconds 600
    } while ($true)
}
Write-Host 'AirSkyBoat is ready on this PC.'
