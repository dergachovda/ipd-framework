---
id: "0013"
status: "accepted"
title: "Standalone ipd CLI Installation in ~/.ipd, Bundled Skill, Semver & Release Pipeline"
created: "2026-12-20T00:00:00Z"
tags: ["v2", "installer", "standalone", "semver", "release"]
symptoms: ["installer coupled user skills to local git checkout", "naive version comparison flagged older releases", "ipd update did not upgrade CLI binary"]
verification: ["uv run pytest -v (35 passed)", "wheel asset inspection", "live bash install.sh --local"]
spec_impact: "minor"
---

# ADR-0013: Standalone ipd CLI Installation in ~/.ipd, Bundled Skill, Semver & Release Pipeline

**Date:** 2026-12-20
**Status:** Accepted

## Context

Running `install.sh` and `ipd update` in `v2.0-rc1` exposed five gaps in standalone distribution:
1. `install.sh` / `install.ps1` installed from the local checkout (`file:///...`) and pointed `~/.ipd/harnesses.json` `source` at `<local-repo>/src/skills/ipd`, coupling user-level skills and `ipd update` to a local Git repository.
2. `src/skills/ipd/SKILL.md` was not bundled inside the Python package wheel, so the installed `ipd` CLI could not self-serve or refresh its own skill.
3. The CLI executable and isolated `uv` tool environment lived under default `uv` directories (`~/.local/bin` / `AppData`) rather than self-contained under `~/.ipd/`, and `~/.ipd/` lacked a plain-text `VERSION` reference.
4. `ipd update` and `ipd version --check` compared versions with naive string inequality (`latest_tag.lstrip("v") != __version__.lstrip("v")`), falsely reporting `update_available: true` for `2.0.0` vs `v0.3.1`, lacked `--pre` support, and did not upgrade the CLI itself.
5. Installer output and `CLI_UPGRADE_LOCKED` hints were not tailored to the active shell environment (PowerShell vs Git Bash/MSYS2 vs POSIX/fish).

## Decision

1. **Bundled thin skill (`src/ipd/assets/skills/ipd/SKILL.md`):** Moved `SKILL.md` into the `ipd` package (`importlib.resources`), removed `src/skills/`, and wired `ipd harnesses` to materialize `~/.ipd/skills/ipd/SKILL.md`, write `~/.ipd/VERSION`, and auto-migrate legacy local-repo `source` paths in `~/.ipd/harnesses.json`.
2. **Self-contained `~/.ipd/` CLI layout:** Configured `install.sh`, `install.ps1`, and `ipd update` to install the CLI via `UV_TOOL_DIR=~/.ipd/tool` and `UV_TOOL_BIN_DIR=~/.ipd/bin` (uninstalling any legacy default-location `ipd-framework` tool), verify/update `PATH` (`uv tool update-shell`), and emit shell-aware activation and fallback instructions.
3. **Semver & `--pre`:** Added stdlib-only `src/ipd/semver.py` (`parse_version`, `is_newer_version` handling `-rc1`, `.dev0`, and 2-part tags) and `--pre` on `ipd version --check` and `ipd update`.
4. **Automatic CLI self-upgrade:** Updated `ipd update` to upgrade via `uv tool install --force` (preferring attached `.whl` release assets, falling back to `git+...@<tag>`), remove the local `.git` dirty-worktree check, and refresh `~/.ipd/skills/ipd`, `~/.ipd/VERSION`, and registered harnesses.
5. **CI & Release workflows:** Added `.github/workflows/ci.yml` (cross-platform `pytest` + wheel asset check) and `.github/workflows/release.yml` (building wheel/sdist, smoke-testing `~/.ipd/` install, generating `SHA256SUMS.txt`, and publishing GitHub Releases on `v*` tags).

## Alternatives Considered

- **Prebuilt single-file Python binaries (PyInstaller/Nuitka/PyApp) now** — deferred in favor of Python + `uv` standalone wheels/tags now and single-file binaries with the future Rust port.
- **Omitting `source` from `~/.ipd/harnesses.json`** — rejected so harnesses continue to have a canonical user-owned skill directory (`~/.ipd/skills/ipd`) on disk.

## Consequences

- Target user environments have zero runtime or update-time dependency on any local `ipd-framework` checkout, with all user-level CLI artifacts consolidated under `~/.ipd/`.
- `SPEC.md`, `CONSTITUTION.md`, `README.md`, `MIGRATION.md`, and `CHANGELOG.md` updated (`spec_impact: minor`).
- Verified with 35 passing tests (`tests/test_semver.py`, `tests/test_harnesses.py`, `tests/test_commands.py`, and golden contract `tests/fixtures/10_harnesses_standalone.json`), wheel inspection, and live `bash install.sh --local`.

## Learnings

- Consolidating `UV_TOOL_DIR`, `UV_TOOL_BIN_DIR`, `VERSION`, `skills/`, and `harnesses.json` under `~/.ipd/` makes the standalone CLI easy to inspect, relocate, and clean up.
- Cross-platform Windows tools invoked from both PowerShell and Git Bash (`MSYSTEM`) benefit from shell-aware environment variable syntax in error hints and installer output.
