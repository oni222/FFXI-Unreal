# Close Play-Local before stopping the isolated training services.
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'RillASB'
foreach ($name in 'xi_map','xi_search','xi_connect','xi_world') {
    foreach ($proc in (Get-Process -Name $name -ErrorAction SilentlyContinue)) {
        if ($proc.Path -eq "$base\server\$name.exe") {
            Stop-Process -InputObject $proc
            $proc.WaitForExit(5000) | Out-Null
        }
    }
}
$db="$base\mariadb-11.4.14-winx64\bin"
if (Get-Process -Name mariadbd -ErrorAction SilentlyContinue | Where-Object Path -eq "$db\mariadbd.exe") {
    & "$db\mariadb-admin.exe" "--defaults-file=$base\root.ini" shutdown
    if ($LASTEXITCODE) {throw "Database shutdown failed"}
}
