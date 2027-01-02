$prev=''
$last=''
while ($true) {
 try {
  $s=Get-Content -Raw -LiteralPath "$PSScriptRoot\status.json" -ErrorAction Stop | ConvertFrom-Json
  $label="Qwen live  |  $($s.completed)/$($s.total) saved  |  $($s.state)  |  $($s.job)"
  $Host.UI.RawUI.WindowTitle=$label
  $body=[IO.File]::ReadAllText("$PSScriptRoot\live.txt")
  if($body.Length -and (!$prev -or !$body.StartsWith($prev,[StringComparison]::Ordinal))){
    Clear-Host
    Write-Host $label -ForegroundColor Cyan
    Write-Host 'Waiting for text from Mjolnir. Closing the viewer leaves the queue running.' -ForegroundColor DarkGray
    $prev=''
  }
  if($body.Length -gt $prev.Length){
   [Console]::Write($body.Substring($prev.Length))
   $prev=$body
  }
  if($last -ne $label -and $s.state -ne 'working'){ Write-Host "`n`n$label" -ForegroundColor Cyan }
  $last=$label
 } catch {}
 Start-Sleep -Milliseconds 125
}
