param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9._-]*$')][string]$SshAlias)
. "$PSScriptRoot\Engine.ps1"
$previous=$env:RILL_SSH_HOST
try {
    $env:RILL_SSH_HOST=$SshAlias
    & $python "$PSScriptRoot\Server\desktop.py" $editor
} finally {
    $env:RILL_SSH_HOST=$previous
}
