param([switch]$Watch,[ValidateRange(0,100)][int]$Detail=45,[string]$InputFolder="$PSScriptRoot\Exports")
. "$PSScriptRoot\Engine.ps1"
if (!(Test-Path "$PSScriptRoot\.pipeline\PIL\Image.py")) {
    & $python -m pip install --only-binary=:all: --target "$PSScriptRoot\.pipeline" Pillow==13.0.0
    if ($LASTEXITCODE) { exit 1 }
}
$env:RILL_DETAIL="$Detail"
if ($Detail -gt 0 -and !(Test-Path "$PSScriptRoot/.pipeline/vulkan/models/realesrgan-x4plus.bin")) {
    $archive=Join-Path $PSScriptRoot '.pipeline/real-20220424.zip'
    Invoke-WebRequest -UseBasicParsing 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip' -OutFile $archive
    if ((Get-FileHash $archive).Hash -ne 'ABC02804E17982A3BE33675E4D471E91EA374E65B70167ABC09E31ACB412802D') { throw 'Real-ESRGAN archive checksum mismatch' }
    Expand-Archive -LiteralPath $archive -DestinationPath "$PSScriptRoot/.pipeline/vulkan" -Force
}
$flags=@()
if ($Watch) { $flags+='--watch' }
& $python -u "$PSScriptRoot\Tools\Import\run.py" $editor --input $InputFolder @flags
exit $LASTEXITCODE
