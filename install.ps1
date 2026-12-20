# install.ps1 — deploy the ipd-framework Copilot CLI skills to ~/.copilot/skills/
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# init-ipd skill — scaffolds .ipd/ into a repo (one-shot setup)
$initDest = "$env:USERPROFILE\.copilot\skills\init-ipd"
New-Item -ItemType Directory -Force $initDest | Out-Null
Copy-Item "$scriptDir\src\skills\init-ipd\SKILL.md" "$initDest\SKILL.md" -Force
Copy-Item "$scriptDir\src\skills\init-ipd\init-ipd.sh" "$initDest\init-ipd.sh" -Force

# ipd skill — runtime router; surfaces gitignored ./.ipd/ to agents
$ipdDest = "$env:USERPROFILE\.copilot\skills\ipd"
New-Item -ItemType Directory -Force $ipdDest | Out-Null
Copy-Item "$scriptDir\src\skills\ipd\SKILL.md" "$ipdDest\SKILL.md" -Force

# ipd-upgrade skill — upgrade globally installed skills and scripts
$upgradeDest = "$env:USERPROFILE\.copilot\skills\ipd-upgrade"
New-Item -ItemType Directory -Force $upgradeDest | Out-Null
Copy-Item "$scriptDir\src\skills\ipd-upgrade\SKILL.md" "$upgradeDest\SKILL.md" -Force
Copy-Item "$scriptDir\src\skills\ipd-upgrade\ipd-upgrade.sh" "$upgradeDest\ipd-upgrade.sh" -Force

# ipd-upgrade-repo skill — upgrade scaffolded .ipd/ files in a repo
$upgradeRepoDest = "$env:USERPROFILE\.copilot\skills\ipd-upgrade-repo"
New-Item -ItemType Directory -Force $upgradeRepoDest | Out-Null
Copy-Item "$scriptDir\src\skills\ipd-upgrade-repo\SKILL.md" "$upgradeRepoDest\SKILL.md" -Force
Copy-Item "$scriptDir\src\skills\ipd-upgrade-repo\ipd-upgrade-repo.sh" "$upgradeRepoDest\ipd-upgrade-repo.sh" -Force

$scriptsDest = "$env:USERPROFILE\.ipd-framework\scripts"
New-Item -ItemType Directory -Force $scriptsDest | Out-Null
Copy-Item "$scriptDir\src\scripts\init-ipd.sh" "$scriptsDest\init-ipd.sh" -Force
Copy-Item "$scriptDir\src\scripts\get-next-ipd-id.sh" "$scriptsDest\get-next-ipd-id.sh" -Force
Copy-Item "$scriptDir\src\scripts\session-status.sh" "$scriptsDest\session-status.sh" -Force
Copy-Item "$scriptDir\src\scripts\check-latest-github-version.sh" "$scriptsDest\check-latest-github-version.sh" -Force

$templatesDest = "$env:USERPROFILE\.ipd-framework\templates"
New-Item -ItemType Directory -Force $templatesDest | Out-Null
Copy-Item "$scriptDir\src\templates\*" $templatesDest -Force

# Record the installed version
$versionFile = "$env:USERPROFILE\.ipd-framework\VERSION"
Copy-Item "$scriptDir\VERSION" $versionFile -Force

Write-Host ""
Write-Host "✅ ipd-framework skills installed."
Write-Host "   Skills:    $initDest"
Write-Host "             $ipdDest"
Write-Host "             $upgradeDest"
Write-Host "             $upgradeRepoDest"
Write-Host "   Scripts:   $scriptsDest"
Write-Host "   Templates: $templatesDest"
Write-Host "   Version:   $versionFile"
Write-Host ""
Write-Host "Open a repo and run: init-ipd   (one-time setup)"
Write-Host "Then operate with:   /ipd <new|plan|work|done|status|help>"
Write-Host "To upgrade in the future: ipd-upgrade (global skills) or ipd-upgrade-repo (repo files)"
