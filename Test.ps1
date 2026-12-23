. "$PSScriptRoot\Engine.ps1"
& $python "$PSScriptRoot\Tools\test_bridge.py"
if ($LASTEXITCODE) { exit 1 }
& $editor $project -run=pythonscript "-script=$PSScriptRoot\Tools\check.py" -unattended -nullrhi -nosound -nop4 -stdout -FullStdOutLogOutput
exit $LASTEXITCODE
