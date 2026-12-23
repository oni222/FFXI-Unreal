. "$PSScriptRoot\Engine.ps1"
$log=Join-Path $PSScriptRoot 'Saved\PlayerTest.log'
& $editor $project -game -windowed -ResX=960 -ResY=540 -unattended -nosound -nop4 -stdout -FullStdOutLogOutput -benchmark -fps=30 -benchmarkseconds=6 -HumeTest *> $log
if ($LASTEXITCODE) { throw "Unreal failed. See $log" }
$states = (Select-String -Path $log -Pattern 'LogBlueprintUserMessages: .*Hume: (Idle|Walk|Run|Jump)' | ForEach-Object { $_.Matches[0].Groups[1].Value }) -join ' '
if ($states -ne 'Idle Walk Run Jump Run Walk Idle') { throw "Unexpected sequence $states. See $log" }
Write-Output "Passed $states"
