---
name: ipd-upgrade-repo
description: Upgrade the scaffolded .ipd/ (or ipd/) files in the current repository to the latest ipd-framework version. Updates AGENTS.md, scripts, and templates while backing up or preserving any user customizations. Compare versions before updating and warn if local changes exist.
allowed-tools: shell
---

# ipd-upgrade-repo

Upgrade the scaffolded IPD workflow files in the current repository to match the latest framework version.

## Usage

```
ipd-upgrade-repo
```

Runs in the current directory. Detects `.ipd/` or `ipd/` and upgrades framework-owned files.

## What It Does

1. **Detect repo scaffold** — looks for `.ipd/AGENTS.md` or `ipd/AGENTS.md`.
2. **Check version** — reads `.ipd/.version` (or `ipd/.version`) to see the installed scaffold version.
3. **Fetch latest** — downloads the latest templates, scripts, and AGENTS.md from GitHub.
4. **Compare & warn** — if the repo scaffold is already at the latest version, reports "up to date"; if framework files have local edits, creates backups before updating.
5. **Update framework files** — replaces:
   - `AGENTS.md` (workflow specification)
   - `scripts/` (tooling)
   - `ideas/0000-template.md`, `plans/0000-template.md`, `decisions/0000-template.md`
6. **Preserve user files** — never touches `.ipd/log.md`, `.ipd/ideas/NNNN-*.md`, `.ipd/plans/NNNN-*.md`, `.ipd/decisions/NNNN-*.md`, `.ipd/nextid`, or `.ipd/.sessions/`
7. **Update version** — writes the new framework version to `.ipd/.version` (or `ipd/.version`).

## Backups

If the agent detects local edits to `AGENTS.md` or template files, a backup is created:
- `AGENTS.md` → `AGENTS.md.backup`
- `0000-template.md` → `0000-template.md.backup`

After upgrade, you can review diffs and cherry-pick changes if needed.

## Offline Behavior

If GitHub is unreachable, reports network unavailability. No changes are made.

## Example

```
# Upgrade the .ipd/ in the current repo
ipd-upgrade-repo

# Result: repo scaffold is now at the latest framework version
# User work items (.ipd/ideas/0001-*.md, etc.) are untouched
```

## See Also

- `ipd-upgrade` — upgrade globally installed skills
- `init-ipd` — scaffold .ipd/ in a new repo
