$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    python "$PSScriptRoot\run_tests.py"
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $code
