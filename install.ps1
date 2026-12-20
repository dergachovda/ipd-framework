# install.ps1 — install the standalone ipd CLI and thin user-level ipd skill
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "Error: 'uv' is required to install ipd-framework v2. See https://docs.astral.sh/uv/"
    exit 1
}

& uv tool install --force $scriptDir
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& uv run --project $scriptDir python -m ipd.harnesses --source "$scriptDir\src\skills\ipd" @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Installed ipd CLI and thin 'ipd' skill."
Write-Host "Harness registry: ~/.ipd/harnesses.json"
Write-Host "Run 'ipd help' to inspect available commands."
