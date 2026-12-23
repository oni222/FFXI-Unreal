. "$PSScriptRoot\..\Engine.ps1"
$localRoot=Join-Path $env:LOCALAPPDATA "RillASB"
$server=Join-Path $localRoot "server"
$pin="6aaefe352ad86e5b876b839a498bb78873709152"
New-Item -ItemType Directory -Force -Path $localRoot | Out-Null
if (!(Test-Path $server)) {
    git clone --no-checkout https://github.com/AirSkyBoat/AirSkyBoat.git $server
    if ($LASTEXITCODE) { throw "Clone failed" }
    git -C $server checkout --detach $pin
    if ($LASTEXITCODE) { throw "Checkout failed" }
}
if ((git -C $server rev-parse HEAD) -ne $pin) { throw "Unexpected server version" }
if (!(Test-Path "$localRoot\mariadb-11.4.14-winx64\bin\mariadb.exe")) {
    $archive=Join-Path $localRoot "db.zip"
    Invoke-WebRequest "https://downloads.mariadb.org/rest-api/mariadb/11.4.14/mariadb-11.4.14-winx64.zip" -OutFile $archive
    if ((Get-FileHash $archive).Hash -ne "9d9b410eb7b65f6616f29d933d76ee90cf7af4ba179a2d437e0f09f5bf6650df") { throw "MariaDB checksum mismatch" }
    tar.exe -xf $archive -C $localRoot
    if ($LASTEXITCODE) { throw "MariaDB extraction failed" }
}
if (!(git -C $server status --porcelain -- login.cert login.key)) {
    & "$PSScriptRoot\Certificate.ps1"
}
& $python "$PSScriptRoot\local.py" db
if ($LASTEXITCODE) { throw "Database initialization failed" }
& $python "$PSScriptRoot\local.py" build
if ($LASTEXITCODE) { throw "AirSkyBoat compilation failed" }
Copy-Item "$PSScriptRoot\rill_npcs.lua" "$server\modules\rill_npcs.lua"
if (!(Select-String -Quiet '^rill_npcs\.lua$' "$server\modules\init.txt")) {
    [IO.File]::AppendAllText("$server\modules\init.txt","`nrill_npcs.lua`n")
}
