---
id: "0012"
status: "accepted"
title: "ipd-framework v2 — Inversion-of-Control Architecture & CLI Contract"
created: "2026-12-20T00:00:00Z"
tags: ["v2", "architecture", "cli", "ioc"]
symptoms: ["v1 bash scripts leaked IPD internals into target repos", "Windows MSYS2 friction", "non-deterministic prose index edits"]
verification: ["uv run pytest -v (29 passed including 10 golden contract fixtures)"]
spec_impact: "breaking"
---

# ADR-0012: ipd-framework v2 — Inversion-of-Control Architecture & CLI Contract

**Date:** 2026-12-20
**Status:** Accepted

## Context

`ipd-framework` v1 (`0.4.0`) relied on 4 bash skills, per-repo `.ipd/scripts/` + `.ipd/AGENTS.md` copies, `.sessions/` claim files, and hardcoded Git commit conventions. That leaked IPD internals into target repositories, required Git Bash / MSYS2 on Windows, and left state/index integrity to LLM prose edits.

## Decision

Adopted an Inversion-of-Control v2 architecture (`2.0.0`) defined in [CONSTITUTION.md](../../CONSTITUTION.md) and [SPEC.md](../../SPEC.md):
- Built a standalone zero-dependency Python 3.11+ `ipd` CLI (`src/ipd/`, managed via `uv`) implementing `schema_version: 1` JSON envelopes, transient `nextid.lock` (`O_CREAT | O_EXCL` with 30s TTL / dead-PID recovery), deterministic YAML frontmatter, flat `NNNN` decomposition (`ipd split`) with `OPEN_CHILDREN` umbrella guardrail (`ipd close`), `doctor`, `version`, `help`, `sync`, `search`, and `update`.
- Made `.ipd/` git-excluded by default (`.git/info/exclude`), with `--committed` to track `.ipd/` in Git, and decoupled Git commit policy from IPD.
- Collapsed the 4 v1 skills into one 5-line thin `ipd` skill (`src/skills/ipd/SKILL.md`) with shared harness registration (`~/.ipd/harnesses.json` via `src/ipd/harnesses.py`).
- Gated the CLI contract with 10 subprocess golden contract fixtures (`tests/fixtures/*.json`) and unit tests (`29 passed`).

## Alternatives Considered

- **Keeping bash scripts + 4 skills** — rejected due to Windows MSYS2 friction, duplicated per-repo manifests, and non-deterministic prose edits.
- **Starting directly in Rust** — deferred; Python + `uv` delivers rapid iteration behind `tests/fixtures/*.json` so a future Rust port can swap in via `IPD_BIN`.

## Consequences

- Target repositories stay IPD-agnostic (`AGENTS.md`, `SPEC.md`, `docs/adr/`).
- v1 repos upgrading to `2.0.0` follow [MIGRATION.md](../../MIGRATION.md) (moving `.ipd/decisions/` to `docs/adr/`, adding YAML frontmatter, and removing v1 `.ipd/` scripts/sessions).

## Learnings

- Subprocess golden fixtures using `IPD_BIN` cleanly decouple contract verification from implementation language.
- Separating deterministic CLI state mutations from conversational agent workflows keeps both layers small and testable.
