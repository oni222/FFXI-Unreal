. "$PSScriptRoot\Engine.ps1"
if (Test-Path "$PSScriptRoot\Saved\SDK\HostWin64") {
    $env:UE_SDKS_ROOT="$PSScriptRoot\Saved\SDK"
}
& "$engine\Build\BatchFiles\Build.bat" UnrealEditor Win64 Development "-Project=$project" "-Plugin=$PSScriptRoot\Plugins\RillLogin\RillLogin.uplugin" -NoHotReloadFromIDE -ForceHeaderGeneration -NoUBA -MaxParallelActions=6
if ($LASTEXITCODE) { throw "Login plugin build failed. Check the Windows C++ toolchain and .NET Framework SDK." }
