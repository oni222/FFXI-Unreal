. "$PSScriptRoot\Engine.ps1"
& "$PSScriptRoot\Server\Start.ps1"
& $python "$PSScriptRoot\Server\play.py" $editor $project
exit $LASTEXITCODE
