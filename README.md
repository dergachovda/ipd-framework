# ipd-framework

A standalone **IPD (Ideas → Plans → Decisions) + SDD (Spec-Driven Development)** CLI and thin agent skill.

See [CONSTITUTION.md](CONSTITUTION.md) for architectural principles and [SPEC.md](SPEC.md) for the `schema_version: 1` CLI/JSON contract. Upgrading from v1 (`0.4.0`)? See [MIGRATION.md](MIGRATION.md).

## Core Concept (Inversion of Control)

- **Target repositories stay IPD-agnostic:** only `AGENTS.md`, `SPEC.md` (system truth), and `docs/adr/` (immutable decision history) are committed project truth.
- **Deterministic CLI engine:** the standalone `ipd` CLI owns locking (`.ipd/nextid.lock`), monotonic `NNNN` ID allocation, YAML frontmatter updates, decomposition (`ipd split`), lifecycle transitions, index generation (`index.json` + `log.md`), health diagnostics (`ipd doctor`), search, and harness link refreshes.
- **Single thin user-level skill:** one concise `ipd` skill delegates `/ipd` agent workflows to `ipd --json <subcommand>` — no per-repo `.ipd/scripts/` or `.sessions/` clutter.
- **Git-policy neutral:** `ipd` never prescribes commit formats or runs `git add`/`git commit` in target repositories.

## Install

Requires Python 3.11+ and [`uv`](https://docs.astral.sh/uv/).

```bash
# Linux / macOS / WSL (latest GitHub Release)
curl -fsSL https://raw.githubusercontent.com/dergachovda/ipd-framework/main/install.sh | bash
```

```powershell
# Windows PowerShell (latest GitHub Release)
irm https://raw.githubusercontent.com/dergachovda/ipd-framework/main/install.ps1 | iex
```

From a local checkout (e.g., for contributors testing uncommitted changes):

```bash
bash install.sh --local
```

```powershell
.\install.ps1 -Local
```

This installs the standalone `ipd` CLI into `~/.ipd/bin/` (with its isolated `uv` environment in `~/.ipd/tool/`) onto `PATH`, writes `~/.ipd/VERSION`, materializes the bundled thin `ipd` skill to `~/.ipd/skills/ipd`, links it for Copilot (`~/.copilot/skills/ipd`), Claude Code (`~/.claude/skills/ipd`), and Antigravity (`~/.gemini/config/skills/ipd`), removes legacy v1 skills, and records `~/.ipd/harnesses.json` (with zero references to any local checkout).

## CLI Commands

Global flags: `--json`, `--repo <path>`, `--dry-run`, `-v`/`--version`, `-h`/`--help`.

| Command | Purpose |
|---|---|
| `ipd init [--adr-dir <path>] [--local \| --committed] [--no-git] [--agents] [--spec] [--readme] [--docs] [--adr]` | Idempotently initialize `.ipd/` (git-excluded via `.git/info/exclude` by default, or tracked with `--committed`) |
| `ipd doctor` | Read-only health diagnostics for `.ipd/`, Git ignore rules, `AGENTS.md` / `SPEC.md` / `README.md` / `docs/adr/`, `AGENTS.md` doc links, and `docs/adr/index.md` |
| `ipd status` | Show `next_id`, `in_progress`, `open_items` (with child progress), and `stale_locks` |
| `ipd next-id <slug> --title "<text>" [--tag <t> ...]` | Atomically claim the next `NNNN` ID and create `.ipd/10_ideas/<NNNN>-<slug>.md` |
| `ipd plan <NNNN> [--start]` | Create `.ipd/20_plans/<NNNN>-<slug>.md` and set status to `planned` (or `in_progress` with `--start`) |
| `ipd split <NNNN> --child "<slug>:<title>" [--kind idea\|plan] [--from-json <path\|->]` | Decompose an oversized item into flat `NNNN` child items linked via `parent`/`children` |
| `ipd set-status <NNNN> <status> [--reason "<text>"]` | Update status (`idea`, `planned`, `in_progress`, `dropped`, `rejected`, `wont_fix`) |
| `ipd close <NNNN> --title "<text>" [--spec-impact none\|minor\|breaking] [--supersedes <NNNN>] [--force]` | Enforce open-children guardrail, write ADR to `adr_dir`, mark item `implemented` |
| `ipd sync [--check]` | Regenerate `.ipd/index.json`, `.ipd/log.md`, `.ipd/30_decisions/index.md`, and `<adr_dir>/index.md` from YAML frontmatter (or exit `3` on drift with `--check`) |
| `ipd migrate` | Upgrade a legacy `.ipd/` layout (`ideas/`, `plans/`) to stage-ordered subfolders |
| `ipd search [--query "<text>"] [--status <state>] [--tag <t>] [--symptom <s>] [--parent <NNNN>] [--include-raws] [--include-docs] [--all]` | Search work items, ADRs, and optionally `.ipd/00_raws/` / `.ipd/40_docs/` |
| `ipd version [--check] [--pre]` | Show CLI/schema version and optionally check GitHub Releases |
| `ipd update [--check] [--pre] [--version <tag>] [--force]` | Upgrade standalone `ipd` CLI from GitHub Releases and refresh `~/.ipd/skills/ipd` + harnesses |
| `ipd harnesses [--harnesses <list>] [--refresh-only] [--keep-legacy]` | Materialize bundled `ipd` skill to `~/.ipd/skills/ipd` and link/refresh harnesses |
| `ipd help [command]` | Show CLI or subcommand usage help |

## Target Repository Layout

```text
AGENTS.md                  # Repository conventions & agent guidance (links SPEC.md & docs/adr/index.md)
SPEC.md                    # System truth (current verified behavior)
docs/adr/                  # Committed immutable ADRs (<NNNN>-<slug>.md)
  index.md                 # Generated IPD-agnostic ADR index table
.ipd/                      # Git-excluded by default (.git/info/exclude), or committed via --committed
  config.json              # schema_version: 1, adr_dir, storage_mode, layout
  nextid                   # Monotonic 4-digit counter
  nextid.lock              # Transient lock (ignored in .gitignore when committed)
  index.json               # Generated machine-readable index
  log.md                   # Generated markdown summary table
  00_raws/                 # Freeform raw notes & scratch thoughts
  10_ideas/                # Work-item ideas (<NNNN>-<slug>.md)
  20_plans/                # Work-item plans (<NNNN>-<slug>.md)
  30_decisions/            # Decisions reference stage
    index.md               # Generated mapping table (NNNN items <-> docs/adr/)
  40_docs/                 # Freeform working/staging documentation
```

## Development & Golden Contract Tests

```bash
uv sync --dev
uv run pytest -v
```

All CLI contracts under `tests/fixtures/*.json` are verified via subprocess execution (`IPD_BIN` override supported for future ports).

## Owner

Dmytro Derhachov — dergachovda@gmail.com
