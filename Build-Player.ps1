. "$PSScriptRoot\Engine.ps1"
& $editor $project "-EnablePlugins=BlueprintToolsets,AnimBlueprintToolset" -run=pythonscript "-script=$PSScriptRoot/Tools/build_player.py" -unattended -nullrhi -nosound -nop4 -stdout -FullStdOutLogOutput
exit $LASTEXITCODE
