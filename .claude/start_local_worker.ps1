param([switch]$Watch)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\lmstudio.env.ps1"
Set-Location (Split-Path -Parent $PSScriptRoot)
if ($Watch) {
    python "$PSScriptRoot\local_worker.py" --watch
} else {
    python "$PSScriptRoot\local_worker.py"
}
exit $LASTEXITCODE
