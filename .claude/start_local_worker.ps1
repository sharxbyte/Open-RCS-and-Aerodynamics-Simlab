$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\lmstudio.env.ps1"
Set-Location (Split-Path -Parent $PSScriptRoot)
python "$PSScriptRoot\local_worker.py"
