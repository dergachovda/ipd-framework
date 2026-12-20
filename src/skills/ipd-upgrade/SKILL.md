---
name: ipd-upgrade
description: Check GitHub for a newer ipd-framework release and upgrade globally installed skills, scripts, and templates if an update is available. Compares the current installed version against the latest, then re-runs install.sh/install.ps1 to refresh ~/.copilot/skills/, ~/.claude/skills/, and ~/.ipd-framework/ without prompting — use before scaffolding or when you notice version drift.
allowed-tools: shell
---

# ipd-upgrade

Check for and apply updates to globally installed ipd-framework skills, scripts, and templates.

## Usage

```
ipd-upgrade [--owner <owner>] [--repo <repo>]
```

- `--owner` — GitHub repo owner (default: `dergachovda`)
- `--repo` — GitHub repo name (default: `ipd-framework`)

## What It Does

1. **Detect installed version** — reads `~/.ipd-framework/VERSION` (written during initial `install.sh`).
2. **Check latest on GitHub** — fetches the latest release version from GitHub Releases API or the `VERSION` file on the `main` branch.
3. **Compare versions** — if latest > installed, proceeds; otherwise reports "already up to date".
4. **Upgrade** — downloads the latest `install.sh`/`install.ps1` and re-runs it, updating:
   - `~/.copilot/skills/init-ipd/` and `~/.copilot/skills/ipd/`
   - `~/.claude/skills/init-ipd/` and `~/.claude/skills/ipd/`
   - `~/.ipd-framework/scripts/` (updated tooling)
   - `~/.ipd-framework/templates/` (new templates)
5. **Post-upgrade** — writes the new version to `~/.ipd-framework/VERSION` and prints success message.

## Offline Behavior

If the network is unavailable or GitHub is unreachable, the skill exits gracefully with a message indicating network unavailability. No changes are made.

## Example

```
# Check for updates and upgrade if available
ipd-upgrade

# Upgrade from a fork
ipd-upgrade --owner myname --repo ipd-framework
```

After upgrade, existing repo scaffolds (`.ipd/` folders) are still using their own installed snapshot. To update a repo's scaffolded files, use the `ipd-upgrade-repo` skill.

## See Also

- `ipd-upgrade-repo` — upgrade scaffolded `.ipd/` files in the current repo
- `init-ipd` — one-time scaffold of `.ipd/` in a new repo
