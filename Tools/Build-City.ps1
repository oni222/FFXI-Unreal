param([Parameter(Mandatory)][string]$Archive,[string]$Noesis="$PSScriptRoot\..\.pipeline\noesis\Noesis64.exe")
. "$PSScriptRoot\..\Engine.ps1"
$work=Join-Path (Split-Path $project) 'Saved\Sandy'
New-Item -Path $work -ItemType Directory -Force | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path $Archive).Path)
try {
    $entry=$zip.GetEntry('ROM/1/31.DAT')
    if (!$entry) {throw 'Zone 230 was not found'}
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,"$work\31.DAT",$true)
} finally {$zip.Dispose()}
$run=Start-Process $Noesis -ArgumentList "?cmode `"$work\31.DAT`" `"$work\City.obj`" -texout .png" -WindowStyle Hidden -PassThru -Wait
if ($run.ExitCode -or !(Test-Path "$work\City.obj")) {throw "Noesis export failed"}
& $python "$PSScriptRoot\city_glb.py"
if ($LASTEXITCODE) {throw 'GLB failed'}
foreach ($script in 'import_city','city_detail','build_city') {
    & $editor $project -run=pythonscript "-script=$PSScriptRoot/$script.py" -unattended -nullrhi -nosound -nop4 -stdout -FullStdOutLogOutput
    if ($LASTEXITCODE) {throw "$script failed"}
}
