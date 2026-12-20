# install.ps1 - install the standalone ipd CLI into ~/.ipd/bin and ~/.ipd/tool and materialize ~/.ipd/skills/ipd
[CmdletBinding()]
param(
    [switch]$Local,
    [switch]$Pre,
    [string]$Version = "",
    [string]$Harnesses = "",
    [switch]$KeepLegacy,
    [switch]$DryRun,
    [switch]$Help
)

$ErrorActionPreference = "Stop"

function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$Command,
        [string[]]$Arguments = @(),
        [switch]$IgnoreExitCode,
        [switch]$Quiet
    )
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        if ($Quiet) {
            & $Command @Arguments 2>$null | Out-Null
        }
        else {
            & $Command @Arguments
        }
        $code = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $prevEap
    }
    if ($IgnoreExitCode) {
        $global:LASTEXITCODE = 0
        return 0
    }
    return $code
}

if ($Help) {
    Write-Host @"
Usage: install.ps1 [OPTIONS]

Install the standalone ipd CLI into ~/.ipd/bin (~/.ipd/tool venv), add it to PATH,
and materialize ~/.ipd/VERSION, ~/.ipd/skills/ipd, and ~/.ipd/harnesses.json.

Options:
  -Local               Build and install from the local repository checkout
  -Version <tag>       Install a specific GitHub release tag (e.g. v2.0.0)
  -Pre                 Include pre-release versions (e.g. v2.0-rc1)
  -Harnesses <list>    Comma-separated subset (copilot,claude,antigravity)
  -KeepLegacy          Do not remove legacy v1 skill directories
  -DryRun              Preview harness registration without mutating disk
  -Help                Show this help message
"@
    return
}

$RepoOwner = "dergachovda"
$RepoName = "ipd-framework"
$ReleasesApi = "https://api.github.com/repos/$RepoOwner/$RepoName/releases"
$RepoGitUrl = "https://github.com/$RepoOwner/$RepoName.git"

$IpdHome = Join-Path $HOME ".ipd"
$IpdToolDir = Join-Path $IpdHome "tool"
$IpdBinDir = Join-Path $IpdHome "bin"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "Error: 'uv' is required to install ipd-framework v2. See https://docs.astral.sh/uv/"
    exit 1
}

# Remove any prior default-location uv tool install so it cannot shadow ~/.ipd/bin/ipd
Invoke-Native -Command "uv" -Arguments @("tool", "uninstall", "ipd-framework") -IgnoreExitCode -Quiet | Out-Null

New-Item -ItemType Directory -Path $IpdHome, $IpdToolDir, $IpdBinDir -Force | Out-Null
$prevToolDir = $env:UV_TOOL_DIR
$prevBinDir = $env:UV_TOOL_BIN_DIR
$env:UV_TOOL_DIR = $IpdToolDir
$env:UV_TOOL_BIN_DIR = $IpdBinDir

try {
    if ($Local) {
        $scriptPath = $MyInvocation.MyCommand.Path
        $scriptDir = if ($scriptPath) { Split-Path -Parent $scriptPath } else { (Get-Location).Path }
        if (-not (Test-Path (Join-Path $scriptDir "pyproject.toml"))) {
            Write-Error "Error: -Local requires running install.ps1 from a local ipd-framework checkout."
            exit 2
        }

        $tmpDir = Join-Path ([System.IO.Path]::GetTempPath()) ("ipd-build-" + [System.Guid]::NewGuid().ToString("N"))
        New-Item -ItemType Directory -Path $tmpDir | Out-Null
        try {
            $rc = Invoke-Native -Command "uv" -Arguments @("build", "--wheel", "--out-dir", $tmpDir, $scriptDir)
            if ($rc -ne 0) { exit $rc }

            $wheel = Get-ChildItem -Path $tmpDir -Filter "ipd_framework-*.whl" | Select-Object -First 1
            if (-not $wheel) {
                Write-Error "Error: Failed to locate built wheel in $tmpDir"
                exit 1
            }

            $rc = Invoke-Native -Command "uv" -Arguments @("tool", "install", "--force", $wheel.FullName)
            if ($rc -ne 0) { exit $rc }
        }
        finally {
            Remove-Item -Path $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    else {
        if ($Version) {
            $tag = if ($Version.StartsWith("v")) { $Version } else { "v$Version" }
            $apiUrl = "$ReleasesApi/tags/$tag"
        }
        elseif ($Pre) {
            $apiUrl = "${ReleasesApi}?per_page=20"
        }
        else {
            $apiUrl = "$ReleasesApi/latest"
        }

        $headers = @{
            "Accept"     = "application/vnd.github+json"
            "User-Agent" = "ipd-installer"
        }
        $response = Invoke-RestMethod -Uri $apiUrl -Headers $headers

        if ($response -is [System.Array]) {
            $candidates = @($response | Where-Object { -not $_.draft -and $_.tag_name })
            if ($candidates.Count -eq 0) {
                Write-Error "Error: No non-draft GitHub releases found at $apiUrl"
                exit 1
            }
            $release = $candidates | Select-Object -First 1
        }
        else {
            $release = $response
        }

        $wheelAsset = @($release.assets | Where-Object { $_.name -like "*.whl" -and $_.browser_download_url }) | Select-Object -First 1
        $installSpec = if ($wheelAsset) {
            $wheelAsset.browser_download_url
        }
        else {
            "git+$RepoGitUrl@$($release.tag_name)"
        }

        $rc = Invoke-Native -Command "uv" -Arguments @("tool", "install", "--force", $installSpec)
        if ($rc -ne 0) { exit $rc }
    }

    $ipdCmd = Join-Path $IpdBinDir "ipd.exe"
    if (-not (Test-Path $ipdCmd)) {
        $ipdCmd = Join-Path $IpdBinDir "ipd"
    }
    if (-not (Test-Path $ipdCmd)) {
        Write-Error "Error: 'ipd' was installed but could not be located in $IpdBinDir"
        exit 1
    }

    $pathNeedsUpdate = $false
    $ipdCommand = Get-Command ipd -ErrorAction SilentlyContinue
    if (-not $ipdCommand -or ((Split-Path -Parent $ipdCommand.Source) -ne $IpdBinDir)) {
        Invoke-Native -Command "uv" -Arguments @("tool", "update-shell") -IgnoreExitCode -Quiet | Out-Null
        $pathNeedsUpdate = $true
    }

    $harnessArgs = @("harnesses")
    if ($Harnesses) {
        $harnessArgs += @("--harnesses", $Harnesses)
    }
    if ($KeepLegacy) {
        $harnessArgs += "--keep-legacy"
    }
    if ($DryRun) {
        $harnessArgs += "--dry-run"
    }

    $rc = Invoke-Native -Command $ipdCmd -Arguments $harnessArgs
    if ($rc -ne 0) { exit $rc }

    Write-Host ""
    Write-Host "Installed standalone ipd CLI: $ipdCmd"
    Write-Host "Tool env:         $IpdToolDir"
    Write-Host "Version ref:      $(Join-Path $IpdHome 'VERSION')"
    Write-Host "Skill store:      $(Join-Path $IpdHome 'skills\ipd')"
    Write-Host "Harness registry: $(Join-Path $IpdHome 'harnesses.json')"
    if ($pathNeedsUpdate) {
        Write-Host ""
        Write-Host "PATH update required for this PowerShell session:"
        Write-Host "  uv updated your Windows User PATH (open a new PowerShell window for future sessions)."
        Write-Host "  For this session, run:"
        Write-Host "    `$env:PATH = `"$IpdBinDir;`$env:PATH`""
    }
    Write-Host "Run 'ipd help' to inspect available commands."
}
finally {
    $env:UV_TOOL_DIR = $prevToolDir
    $env:UV_TOOL_BIN_DIR = $prevBinDir
}
