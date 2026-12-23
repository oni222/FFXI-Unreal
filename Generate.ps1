. "$PSScriptRoot\Engine.ps1"
& $editor $project -run=pythonscript "-script=$PSScriptRoot\Tools\scene.py" -unattended -nullrhi -nosound -nop4 -stdout -FullStdOutLogOutput
exit $LASTEXITCODE
