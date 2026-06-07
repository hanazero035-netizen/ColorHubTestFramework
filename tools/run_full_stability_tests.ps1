$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

New-Item -ItemType Directory -Force -Path "reports" | Out-Null

Write-Host "ColorHub full stability test run"
Write-Host "Working directory: $RootDir"
Write-Host "Console log: reports/full_run_console.log"
Write-Host ""

& python "tools/run_full_stability_tests.py"
$ExitCode = $LASTEXITCODE

Write-Host ""
Write-Host "Finished with exit code: $ExitCode"
exit $ExitCode
