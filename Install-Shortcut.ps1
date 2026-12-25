. "$PSScriptRoot\Engine.ps1"
$launcher=Join-Path (Split-Path $python) 'pythonw.exe'
$script=Join-Path $PSScriptRoot 'Server\desktop.py'
foreach ($path in @($launcher,$script,$editor,"$PSScriptRoot\Plugins\RillLogin\Binaries\Win64\UnrealEditor-RillLogin.dll")) {
    if (!(Test-Path -LiteralPath $path)) { throw "Missing $path" }
}
$desktop=[Environment]::GetFolderPath("Desktop")
$shell=New-Object -ComObject WScript.Shell
$link=$shell.CreateShortcut((Join-Path $desktop 'FFXI Unreal - AirSkyBoat.lnk'))
$link.TargetPath=$launcher
$link.Arguments='"'+$script+'" "'+$editor+'"'
$link.WorkingDirectory=$PSScriptRoot
$link.IconLocation=(Join-Path (Split-Path $editor) 'UnrealEditor.exe')+',0'
$link.Description="Start local AirSkyBoat and sign in to FFXI Unreal"
$link.Save()
$link.FullName
