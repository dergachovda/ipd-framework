---
id: "0014"
status: "accepted"
title: "Stage-ordered .ipd/ subfolders with backward-compatible migration"
created: "2026-12-20T16:37:40Z"
tags: ["layout", "storage", "stages"]
symptoms: ["unprefixed .ipd/ideas and .ipd/plans do not sort by lifecycle stage", "no dedicated .ipd/00_raws or .ipd/40_docs folders", "no .ipd/30_decisions mapping to docs/adr"]
verification: ["uv run pytest -v", "uv run ipd --json doctor", "uv run ipd --json sync --check"]
spec_impact: "minor"
---

# ADR-0014: Stage-ordered .ipd/ subfolders with backward-compatible migration

## Context

Previously `.ipd/` contained only `ideas/` and `plans/`. As the workflow grew to include pre-idea raw notes (`00_raws/`), a decisions reference stage (`30_decisions/`), and working documentation (`40_docs/`), alphabetical sorting of unprefixed folders no longer matched lifecycle order. At the same time, canonical ADRs belong in committed `docs/adr/` rather than inside `.ipd/`.

## Decision

1. **Stage-ordered `.ipd/` layout (`"layout": "staged"`):** Newly initialized repositories default to `.ipd/00_raws/`, `.ipd/10_ideas/`, `.ipd/20_plans/`, `.ipd/30_decisions/`, and `.ipd/40_docs/`.
2. **Backward compatibility & `ipd migrate`:** Existing `.ipd/config.json` files omitting `"layout"` default to `"layout": "legacy"` (`.ipd/ideas/`, `.ipd/plans/`), keeping all existing commands functional while `ipd doctor` emits a warning (`ipd.layout`, `fix_hint: "ipd migrate"`). `ipd migrate` atomically upgrades legacy layouts to staged under `.ipd/nextid.lock`, aborting with `MIGRATE_CONFLICT` before mutating disk if any destination collides.
3. **Decisions mapping index (`.ipd/30_decisions/index.md`):** Canonical ADRs stay in `<adr_dir>/` (`docs/adr/` by default). `.ipd/30_decisions/index.md` is a generated markdown mapping table linking each `NNNN` ADR to its `.ipd/10_ideas/` and `.ipd/20_plans/` artifacts and canonical ADR file, checked for drift by `ipd sync` and `ipd doctor`.
4. **Freeform `00_raws/` & `40_docs/`:** Both folders are scaffolded and checked for existence by `ipd doctor`, and optionally searched via `ipd search --include-raws`, `--include-docs`, and `--all`.

## Alternatives Considered

- **Breaking cutover (`schema_version: 2`):** Rejected to avoid breaking existing repositories without an explicit migration step.
- **Per-item ADR stub files in `.ipd/30_decisions/`:** Rejected in favor of a single generated `index.md` mapping table to avoid duplicating ADR metadata across `.ipd/` and `docs/adr/`.
- **Dedicated `ipd raw` / promote subcommands now:** Deferred until freeform usage patterns stabilize.

## Consequences

- File explorers display `.ipd/` stages in lifecycle order (`00_raws` → `10_ideas` → `20_plans` → `30_decisions` → `40_docs`).
- Existing repos continue working without forced breakage and can upgrade with a single `ipd migrate` command.
- `ipd sync` and `ipd doctor` now also guard `.ipd/30_decisions/index.md` against manual drift.

## Learnings

- Defaulting omitted `layout` in `.ipd/config.json` to `"legacy"` preserves `schema_version: 1` compatibility while making `"staged"` the clean default for all new `ipd init` runs.
- Always passing `IpdConfig` into `find_item_files()` ensures staged and legacy paths resolve uniformly across all commands.
