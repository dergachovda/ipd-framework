# AGENTS.md — ipd-framework

## Project Overview

`ipd-framework` ships the standalone `ipd` CLI (Ideas → Plans → Decisions + SDD) and the single thin user-level `ipd` skill that delegates `/ipd` workflows to it.

## Governing Documents

| Document | Purpose | Source |
|---|---|---|
| Constitution | Core concept, Inversion-of-Control principles, layer responsibilities, and tooling strategy. | [CONSTITUTION.md](CONSTITUTION.md) |
| Specification | `schema_version: 1` CLI/JSON contract, storage layout, and golden test requirements. | [SPEC.md](SPEC.md) |
| Migration | Upgrade guide from v1 (`0.4.0`) to v2 (`2.0.0`). | [MIGRATION.md](MIGRATION.md) |

## Available Skills

| Skill | Description | Source |
|---|---|---|
| `ipd` | Thin user-level harness adapter delegating `/ipd` workflows to `ipd --json <subcommand>`. | [src/ipd/assets/skills/ipd/SKILL.md](src/ipd/assets/skills/ipd/SKILL.md) |

## Available Workflows

| Workflow | Description | Instructions |
|---|---|---|
| IPD | Ideas → Plans → Decisions tracking | [.ipd/AGENTS.md](.ipd/AGENTS.md) |

## Tech Stack & Conventions

- CLI engine: Python 3.11+ stdlib only (`dependencies = []`), managed via `uv` ([pyproject.toml](pyproject.toml))
- Verification: `uv run pytest -v` (unit + subprocess golden contract tests in `tests/fixtures/`) and `uv run ipd --help`
- `VERSION` — plain text semantic version; keep in sync with `pyproject.toml` and `src/ipd/__init__.py`
- `CHANGELOG.md` — follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
- **Never commit without explicit owner approval.** Stage with `git add`, summarize, stop and wait.
- **Commit format:** `[NNNN]: short description` — 1–7 words, lowercase, no full stop
