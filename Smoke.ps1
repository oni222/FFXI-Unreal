. "$PSScriptRoot\Engine.ps1"
& $editor $project /Game/Drift/Causeway -game -windowed -ResX=960 -ResY=540 -unattended -nosound -nop4 -stdout -FullStdOutLogOutput -benchmark -fps=30 -benchmarkseconds=10 '-ExecCmds=HighResShot 1'

