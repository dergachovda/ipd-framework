---
id: "0015"
status: "accepted"
title: "Normalize latest_version without leading v prefix"
created: "2026-12-20T17:41:10Z"
tags: ["semver", "cli", "consistency"]
symptoms: ["current_version is 2.0.0 while latest_version is v2.0.0 in ipd update and ipd version --check"]
verification: ["uv run --offline pytest -v", "uv run --offline ipd --json doctor", "uv run --offline ipd --json sync --check"]
spec_impact: "minor"
---

# ADR-0015: Normalize latest_version without leading v prefix

## Context

`ipd update` and `ipd version --check` returned `"current_version": "2.0.0"` alongside `"latest_version": "v2.0.0"` because GitHub Releases `tag_name` carries a `v` prefix while package metadata (`__version__`, `VERSION`, `pyproject.toml`) does not.

## Decision

1. Add `normalize_version_str()` in `src/ipd/semver.py` to strip a leading `v`/`V` prefix when followed by a digit.
2. Apply `normalize_version_str()` to `latest_version` in `ipd version --check` and `ipd update`, while keeping the raw `release["tag_name"]` intact for `_resolve_install_target(release)` so Git fallback URLs (`git+...@v...`) remain valid.

## Alternatives Considered

- **Drop `v` from Git release tags (`2.0.0` instead of `v2.0.0`):** Rejected because `.github/workflows/release.yml`, `install.sh`, `install.ps1`, and existing tags (`v0.3.1`, `v2.0-rc2`, `v2.0.0`) already standardize on `v*` Git tags.

## Consequences

- `version` / `current_version` and `latest_version` now share one canonical semver representation (`"2.0.0"`).
- `install_target` still uses the exact Git tag (`@v2.0.0`) when falling back to Git URLs.

## Learnings

- Separating display/API version normalization (`normalize_version_str`) from Git tag resolution avoids breaking tag-based release URLs.
