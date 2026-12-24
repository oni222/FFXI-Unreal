param([ValidateSet("Sandy","Northern","West")][string]$Region="Sandy",[Parameter(Mandatory)][string]$Archive,[string]$Noesis="$PSScriptRoot\..\.pipeline\noesis\Noesis64.exe")
. "$PSScriptRoot\..\Engine.ps1"
$source=@{Sandy='ROM/1/31.DAT';Northern='ROM/1/32.DAT';West='ROM/0/120.DAT'}[$Region]
$work=Join-Path (Split-Path $project) "Saved\$Region"
$oldRegion=$env:RILL_REGION
try {
$env:RILL_REGION=$Region
New-Item -Path $work -ItemType Directory -Force | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path $Archive).Path)
try {
    $entry=$zip.GetEntry($source)
    if (!$entry) {throw "Missing $source"}
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,"$work\zone.DAT",$true)
} finally {$zip.Dispose()}
$run=Start-Process $Noesis -ArgumentList "?cmode `"$work\zone.DAT`" `"$work\City.obj`" -texout .png" -WindowStyle Hidden -PassThru -Wait
if ($run.ExitCode -or !(Test-Path "$work\City.obj")) {throw "Noesis export failed"}
& $python "$PSScriptRoot\city_glb.py"
if ($LASTEXITCODE) {throw 'GLB failed'}
foreach ($script in 'import_city','city_detail','build_city') {
    & $editor $project -run=pythonscript "-script=$PSScriptRoot/$script.py" -unattended -nullrhi -nosound -nop4 -stdout -FullStdOutLogOutput
    if ($LASTEXITCODE) {throw "$script failed"}
}
} finally { $env:RILL_REGION=$oldRegion }
