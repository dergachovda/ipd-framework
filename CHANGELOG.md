# Changelog

All notable changes to this project will be documented in this file.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)

## [Unreleased]

### Added
- Stage-ordered `.ipd/` subfolders (`00_raws/`, `10_ideas/`, `20_plans/`, `30_decisions/index.md`, `40_docs/`) as the default `"layout": "staged"` for newly initialized repositories.
- `ipd migrate` command to safely upgrade legacy `.ipd/` repositories (`ideas/`, `plans/`) to the stage-ordered layout, with `ipd doctor` emitting an `ipd.layout` warning hint for legacy repos.
- Generated `.ipd/30_decisions/index.md` mapping `NNNN` items (`10_ideas/`, `20_plans/`) to canonical ADRs in `<adr_dir>/`, checked for drift by `ipd sync` and `ipd doctor`.
- Optional `--include-raws`, `--include-docs`, and `--all` flags on `ipd search` to include freeform `.md`/`.txt` files in `.ipd/00_raws/` and `.ipd/40_docs/`.
- Bundled thin `ipd` skill (`src/ipd/assets/skills/ipd/SKILL.md`) inside the Python package and materialized it into `~/.ipd/skills/ipd` alongside `~/.ipd/VERSION` via the new `ipd harnesses` subcommand.
- Stdlib semantic version parser (`src/ipd/semver.py`) and `--pre` pre-release flag on `ipd version --check` and `ipd update`.
- GitHub Actions CI (`.github/workflows/ci.yml`) and Release (`.github/workflows/release.yml`) workflows for cross-platform testing, wheel packaging, checksums, and release publishing.

### Changed
- `install.sh`, `install.ps1`, and `ipd update` now keep the standalone CLI self-contained inside `~/.ipd/` (`~/.ipd/bin/` + `~/.ipd/tool/` via `UV_TOOL_BIN_DIR` / `UV_TOOL_DIR`), default installers to remote GitHub Releases with `PATH` verification (`uv tool update-shell`) and `--local` / `-Local` for detached local wheel builds, auto-migrate legacy local-repo harness `source` paths to `~/.ipd/skills/ipd`, and no longer depend on a local repository `.git` worktree.

### Fixed
- Fixed `update_available` in `ipd version --check` and `ipd update` falsely reporting `true` when installed version (`2.0.0`) is newer than the latest published release (`v0.3.1`).

## [2.0.0] - 2026-12-20

### Added
- [CONSTITUTION.md](CONSTITUTION.md) and [SPEC.md](SPEC.md) defining the v2 Inversion-of-Control architecture, IPD + SDD model, and `schema_version: 1` CLI/JSON contract.
- Standalone Python 3.11+ stdlib `ipd` CLI (`src/ipd/`) managed with `uv` (`pyproject.toml`, `uv.lock`), supporting `--json`, `--repo`, `--dry-run`, `-v`/`--version`, and `-h`/`--help`.
- Atomic transient lock (`nextid.lock` via `O_CREAT | O_EXCL` with 30s TTL / dead-PID recovery), deterministic YAML frontmatter parser/serializer, and generated `.ipd/index.json` + `.ipd/log.md`.
- Complete CLI command suite: `init` (local `.git/info/exclude` default, `--committed`, `--no-git`, selective `--agents`/`--spec`/`--readme`/`--docs`/`--adr`), `doctor`, `status`, `next-id`, `plan`, `split` (batch flat `NNNN` decomposition + cycle detection), `set-status`, `close` (open-children umbrella guardrail + ADR supersession), `sync [--check]`, `search`, `version [--check]`, `update`, and `help`.
- Shared harness installer and registry (`src/ipd/harnesses.py`, `~/.ipd/harnesses.json`) supporting Copilot, Claude Code, and Antigravity.
- Subprocess golden contract test suite (`tests/fixtures/*.json`) and unit tests (`tests/test_core.py`, `tests/test_commands.py`, `tests/test_harnesses.py`).
- [MIGRATION.md](MIGRATION.md) documenting the v1 (`0.4.0`) to v2 (`2.0.0`) upgrade path.

### Changed
- Collapsed the 4 v1 skills into a single thin user-level `ipd` skill (`src/skills/ipd/SKILL.md`) delegating to `ipd --json <subcommand>`.
- Updated `install.sh` and `install.ps1` to install the `ipd` CLI via `uv tool install` and register harnesses via `python -m ipd.harnesses`.
- Decoupled Git commit policy from IPD and moved final ADRs to `docs/adr/` (configurable via `--adr-dir`).

### Removed
- Obsolete v1 bash scripts (`src/scripts/`), markdown templates (`src/templates/`), legacy skills (`init-ipd`, `ipd-upgrade`, `ipd-upgrade-repo`), and `.sessions/` tracking.

## [0.4.0] - 2026-09-15

### Added
- `src/skills/ipd-upgrade/` — new `ipd-upgrade` skill. Checks GitHub for a newer ipd-framework release and upgrades globally installed skills, scripts, and templates (`~/.copilot/skills/`, `~/.claude/skills/`, `~/.ipd-framework/scripts/`, `~/.ipd-framework/templates/`). Compares installed `VERSION` against latest release; fails gracefully offline.
- `src/skills/ipd-upgrade-repo/` — new `ipd-upgrade-repo` skill. Upgrades scaffolded `.ipd/` (or `ipd/`) files in a repository to match the latest framework version. Updates `AGENTS.md`, `scripts/`, and templates while preserving user work items (`.ipd/log.md`, `.ipd/ideas/NNNN-*.md`, etc.). Creates backups of any locally-modified framework files.
- `src/scripts/check-latest-github-version.sh` — shared helper script that fetches the latest ipd-framework version from GitHub Releases API or the `VERSION` file on `main` branch. Used by both upgrade skills.
- `install.sh`, `install.ps1` — now install `ipd-upgrade` and `ipd-upgrade-repo` skills to `~/.copilot/skills/` and `~/.claude/skills/`. Also copy `check-latest-github-version.sh` to `~/.ipd-framework/scripts/` and record the installed `VERSION` in `~/.ipd-framework/VERSION` for upgrade detection.
- `.ipd/.version` tracking — when `init-ipd` scaffolds a new repo, it now writes the current framework version to `.ipd/.version` for efficient upgrade checks.

### Changed
- Root `AGENTS.md` — updated **Available Skills** table to list `ipd-upgrade` and `ipd-upgrade-repo` alongside existing skills.

## [0.3.1] - 2026-08-05

### Changed
- `src/scripts/init-ipd.sh` — add `.ipd/` to the repository-local `.git/info/exclude` instead of modifying the tracked `.gitignore`.
- `src/skills/ipd/SKILL.md` — improved IPD skill detection to support both `.ipd/` and `ipd/` folder naming conventions. Detection now uses POSIX-compatible for-loop pattern and captures folder name for use throughout workflow. All step references now use `$ipd_dir` variable placeholder instead of hardcoded `.ipd/` paths. Removed unreliable `ls | grep` alternative method.


## [0.3.0] - 2026-07-27

### Added
- `src/skills/ipd/SKILL.md` — runtime `ipd` skill. Detects a gitignored `./.ipd/AGENTS.md`, loads it as the authoritative workflow spec, and routes `/ipd <subcommand>` (`new`, `idea`, `plan`, `work`, `done`, `status`, `lint`, `fix`, `help`) to the existing `.ipd/scripts/*` tooling. When `.ipd/` is absent, prompts the user before running `init-ipd` — never auto-initializes.

### Changed
- `install.sh`, `install.ps1` — deploy the new `ipd` skill to `~/.copilot/skills/ipd/` alongside `init-ipd`.
- Root `AGENTS.md` — now lists both shipped skills in a new **Available Skills** table.

## [0.1.3] - 2026-06-17

### Added
- `src/templates/ROOT_AGENTS.md` — routing-layer template for root `AGENTS.md` (project overview + workflow directory)
- `src/templates/CLAUDE.md` — pointer template (`See AGENTS.md`) for co-agents pattern
- `CLAUDE.md` at repo root — ipd-framework now uses the pattern itself

### Changed
- `init-ipd.sh`: root `AGENTS.md` is now generated from `ROOT_AGENTS.md` (routing layer) instead of being a copy of `.ipd/AGENTS.md`; generation is idempotent (skipped if file exists)
- `init-ipd.sh`: now also generates `CLAUDE.md` in the target repo root (idempotent)
- `AGENTS.md` at repo root: refactored to routing layer (project conventions + workflow directory table); IPD workflow mechanics remain in `.ipd/AGENTS.md`



## [0.1.0] - 2026-05-04

### Added
- Initial release: `init-ipd` Copilot CLI skill
- `get-next-ipd-id.sh` — atomic ID counter with GUID lock
- `session-status.sh` — show active session slots
- Templates: idea, plan, decision
- `.ipd/AGENTS.md` template — standalone agent manifest
