# SPEC.md — ipd-framework v2 CLI & Storage Contract

**Schema Version:** `1`
**Status:** Active (v2.0.0)
**Constitution:** [CONSTITUTION.md](CONSTITUTION.md)

---

## 1. Storage & Git Contract

### Target Repository Layout

- **IPD-agnostic project truth (committed):**
  - `AGENTS.md` (when scaffolded via `ipd init --agents`, links `SPEC.md` and `<adr_dir>/index.md` without referencing IPD)
  - `SPEC.md` (optional, created when `ipd init --spec` / `--with-spec` is passed)
  - `docs/adr/` (default ADR directory; configurable via `--adr-dir <path>`) and `docs/adr/index.md` (generated IPD-agnostic ADR index table)
- **Tracker & work items (`.ipd/`, git-excluded by default via `.git/info/exclude`, or committed via `--committed`):**
  - `.ipd/config.json` — stores `schema_version` (`1`), `adr_dir`, `storage_mode` (`"local"` | `"committed"`, default `"local"`), and `layout` (`"staged"` default for new repos, or `"legacy"` when omitted in pre-existing configs)
  - `.ipd/nextid` — plain-text monotonic counter
  - `.ipd/index.json` — machine-readable work-item index
  - `.ipd/log.md` — derived markdown index generated from YAML frontmatter / `index.json`
  - **Stage-ordered subfolders (`"layout": "staged"`, default for new repos):**
    - `.ipd/00_raws/` — freeform raw notes, scratch thoughts, and unstructured inputs (no `NNNN` IDs required)
    - `.ipd/10_ideas/` — formal idea stubs and specifications (`<NNNN>-<slug>.md`)
    - `.ipd/20_plans/` — implementation plans (`<NNNN>-<slug>.md`)
    - `.ipd/30_decisions/` — contains only the generated `index.md` mapping `NNNN` items (`../10_ideas/`, `../20_plans/`) to canonical ADRs in `<adr_dir>/`
    - `.ipd/40_docs/` — freeform working/staging documentation artifacts (no `NNNN` IDs required)
  - **Legacy layout (`"layout": "legacy"`, when `layout` is omitted):** `.ipd/ideas/` and `.ipd/plans/` remain supported until upgraded with `ipd migrate`.
- **Ephemeral state (`.ipd/`, `.gitignore`d when committed):**
  - `.ipd/nextid.lock` — transient lock file (`.sessions/` is removed in v2)

> When `storage_mode` is `"local"` (the default), `.ipd/` is added to `.git/info/exclude`. When `--committed` is passed, only `.ipd/nextid.lock` is ignored in `.gitignore`. Outside a Git repository (`--no-git` or auto-detected), `ipd init` initializes `.ipd/` cleanly without touching Git metadata.

### User-Level Configuration

- `~/.ipd/bin/` — standalone `ipd` / `ipd.exe` executable on `PATH` (`UV_TOOL_BIN_DIR`).
- `~/.ipd/tool/` — isolated `uv` tool environment (`UV_TOOL_DIR`).
- `~/.ipd/VERSION` — plain-text installed CLI version reference (e.g., `2.0.0`).
- `~/.ipd/skills/ipd/` — canonical user-owned directory populated from the `SKILL.md` bundled inside the `ipd` package (zero references to any local `ipd-framework` checkout).
- `~/.ipd/harnesses.json` — registry of connected agent harnesses (Antigravity, Claude Code, Copilot) whose single thin `ipd` skill link points to `~/.ipd/skills/ipd` and is refreshed by `ipd harnesses` and `ipd update`.

---

## 2. Identifiers, Frontmatter Schema & Lifecycle

### Canonical ID

- **Format:** 4-digit zero-padded monotonic integer `NNNN` (`0000` is reserved; IDs are never reused).
- Unifies v1 `NNNN`, `PLAN-NNNN`, and `IPD-NNNN` drift into one canonical `NNNN` identifier.

### YAML Frontmatter Schema

All work items and ADRs use YAML frontmatter so the CLI can read and update metadata deterministically without touching prose bodies.

- **Work items (`.ipd/10_ideas/<NNNN>-<slug>.md`, `.ipd/20_plans/<NNNN>-<slug>.md`, or `.ipd/ideas/` / `.ipd/plans/` in legacy layout):**
  - Required: `id`, `kind` (`idea` | `plan`), `status`, `title`, `created`, `updated`
  - Optional: `parent`, `children`, `tags`, `reason`
  - Plan files include a `## Verification / Acceptance Criteria` section (and do **not** include a `## Commit message` section).
- **ADRs (`<adr_dir>/<NNNN>-<slug>.md`):**
  - Required: `id`, `status` (`accepted` | `superseded`), `title`, `created`, `tags`, `symptoms`, `verification`, `spec_impact` (`none` | `minor` | `breaking`)
  - Optional: `supersedes`, `superseded_by`
  - ADR prose bodies are immutable; `ipd close --supersedes <OLD>` updates only frontmatter `status` and `superseded_by` on the old ADR.

### Single Canonical Lifecycle Status

| Artifact | Valid States |
|---|---|
| **Work item (`NNNN`)** | `idea` → `planned` → `in_progress` → `implemented`, or terminal `dropped` / `rejected` / `wont_fix` |
| **ADR (`NNNN`)** | `accepted` → `superseded` |

The CLI keeps idea and plan frontmatter `status` synchronized for the same `NNNN`.

### Decomposition (`parent` / `children`)

- **Flat child IDs:** Every child item receives a standard monotonic `NNNN` ID (never hierarchical sub-IDs).
- **Metadata links:** Each child records `parent: <NNNN>`, and the parent records `children: [<NNNN>, ...]`. Recursive splitting is supported; dependency cycles are rejected with exit code `2`.
- **Parent umbrella lifecycle:** After decomposition, the parent remains open (`planned` / `in_progress`) tracking child progress in `index.json` and generated `log.md`.
- **Closure guardrail:** `ipd close <parent>` requires all children to be in a terminal state (`implemented`, `dropped`, `rejected`, `wont_fix`), unless `--force` is passed. Attempting to close a parent with open children without `--force` returns exit code `2` (`OPEN_CHILDREN`).

### Transient Lock & Crash Recovery

- ID allocation acquires `.ipd/nextid.lock` atomically (`O_CREAT | O_EXCL`), writing the local PID and ISO-8601 UTC timestamp, and releases it immediately after updating `.ipd/nextid`.
- Stale locks past TTL (default `30s` or dead local PID) are reported by `ipd status` (`stale_locks`) and safely recoverable; active contention past timeout exits with code `3` (`LOCK_TIMEOUT`).

---

## 3. CLI & JSON Contract (`schema_version: 1`)

### Global Flags

| Flag | Behavior |
|---|---|
| `--json` | Emit a single JSON object on `stdout`; route all human logs/diagnostics to `stderr`. |
| `--repo <path>` | Target repository root (defaults to current working directory). |
| `--dry-run` | Compute and report intended changes without mutating disk state. |

### Exit Codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `2` | Invalid arguments or state conflict |
| `3` | Filesystem error, lock timeout, or invalid data |
| `4` | Network or GitHub release error |

### JSON Envelope

Success (`ok: true`):

```json
{
  "schema_version": 1,
  "ok": true,
  "command": "status",
  "data": {},
  "error": null
}
```

Failure (`ok: false`):

```json
{
  "schema_version": 1,
  "ok": false,
  "command": "next-id",
  "data": null,
  "error": {
    "code": "LOCK_TIMEOUT",
    "message": "Timed out waiting for .ipd/nextid.lock"
  }
}
```

### Commands

Canonical subcommands only (plus `-v`/`--version` and `-h`/`--help`).

1. **`ipd init [--adr-dir <path>] [--local | --committed] [--no-git] [--agents] [--spec | --with-spec] [--readme] [--docs] [--adr]`**
   - Idempotent setup. Creates `.ipd/config.json` (`schema_version: 1`, default `storage_mode: "local"`, `layout: "staged"`), `.ipd/nextid`, `.ipd/index.json`, `.ipd/log.md`, stage-ordered subfolders (`00_raws`, `10_ideas`, `20_plans`, `30_decisions/index.md`, `40_docs`), and `.git/info/exclude` rule for `.ipd/` (or `.gitignore` rule for `.ipd/nextid.lock` when `--committed` is passed; skips Git files with `--no-git` or outside a Git repo). Preserves existing `.ipd/` and existing project-truth files (`AGENTS.md`, `SPEC.md`, `README.md`, `<adr_dir>`, `<adr_dir>/index.md`). Selective flags (`--agents`, `--spec`/`--with-spec`, `--readme`, `--docs`, `--adr`) create only the requested missing artifacts (`--agents` links `SPEC.md` and `<adr_dir>/index.md`; `--adr` creates `<adr_dir>` and `<adr_dir>/index.md`). Returns `already_initialized`, `missing_recommended`, and `issues` from shared doctor checks.
2. **`ipd doctor`**
   - Read-only health check validating `.ipd/` structure, `config.json`, `layout` (`ipd.layout` warning with `fix_hint: "ipd migrate"` for legacy repos), `nextid`, frontmatter/index/decisions-index drift, stale locks, Git ignore hygiene, presence/validity of `AGENTS.md`, `SPEC.md`, `README.md`, and `<adr_dir>`, `AGENTS.md` references to `SPEC.md` and `<adr_dir>/index.md` (`project.agents_refs`), and `<adr_dir>/index.md` presence/sync (`project.adr_index`). Returns `{healthy, ipd_ok, project_ok, checks, issues}` (`exit 0`).
3. **`ipd version [--check] [--pre]`**
   - Returns `{version, schema_version}` offline. With `--check`, queries GitHub Releases API (`releases/latest`, or `/releases?per_page=20` with `--pre`) and includes `{latest_version, prerelease, update_available}` using semantic version comparison (`latest > current`; `exit 4` on network failure). `latest_version` is normalized without a leading `v` prefix (matching `version`).
4. **`ipd help [command]`**
   - Prints CLI or subcommand usage help (`exit 0`; JSON envelope `{command, help}` when `--json` is set; `exit 2` for unknown command).
5. **`ipd status`**
   - Returns `next_id`, `in_progress`, `open_items` (including parent/child decomposition progress when children exist), and `stale_locks`.
6. **`ipd next-id <slug> --title "<text>" [--tag <t> ...]`**
   - Atomically claims the next `NNNN` under `.ipd/nextid.lock`, creates the idea stub in `.ipd/10_ideas/` (or `.ipd/ideas/` in legacy layout) with YAML frontmatter (`status: idea`), and updates `index.json`/`log.md`.
7. **`ipd plan <NNNN> [--start]`**
   - Creates `.ipd/20_plans/<NNNN>-<slug>.md` (or `.ipd/plans/` in legacy layout) with YAML frontmatter and `## Verification / Acceptance Criteria`, sets status to `planned` (or `in_progress` with `--start`), and updates `index.json`/`log.md`.
8. **`ipd split <NNNN> --child "<slug>:<title>" [--child ...] [--kind idea|plan] [--from-json <path|->]`**
   - Validates parent `<NNNN>` exists and is non-terminal, and validates all child specs up front (`exit 2` before touching `.ipd/nextid`).
   - Acquires `.ipd/nextid.lock` once to atomically allocate all child `NNNN` IDs in a single batch, creates child stubs with `parent: <NNNN>`, appends child IDs to the parent's `children` list, rebuilds `index.json`/`log.md`, and returns `{ "parent": "<NNNN>", "children": [...] }`.
9. **`ipd set-status <NNNN> <idea|planned|in_progress|dropped|rejected|wont_fix> [--reason "<text>"]`**
   - Updates item frontmatter `status` (and optional `reason`) and rebuilds `index.json`/`log.md`. Rejects `implemented` directly (`exit 2`) — completion must go through `ipd close`.
10. **`ipd close <NNNN> --title "<text>" [--spec-impact none|minor|breaking] [--supersedes <NNNN>] [--tag <t> ...] [--force]`**
    - Enforces the parent-umbrella guardrail (`exit 2`, `OPEN_CHILDREN` if non-terminal children exist without `--force`).
    - Writes the final ADR to `adr_dir`, sets work-item status to `implemented` (and updates only frontmatter `status`/`superseded_by` on `<OLD>` when `--supersedes` is provided), and rebuilds `.ipd/index.json`, `.ipd/log.md`, and `<adr_dir>/index.md`.
11. **`ipd sync [--check]`**
    - Parses YAML frontmatter across `.ipd/10_ideas/`, `.ipd/20_plans/` (or `.ipd/ideas/`, `.ipd/plans/` in legacy layout), and `adr_dir`, validates consistency, and regenerates `index.json`, `log.md`, `.ipd/30_decisions/index.md` (when staged), and `<adr_dir>/index.md` (when `adr_dir` exists). With `--check`, exits non-zero (`exit 3`) if drift is detected without mutating files.
12. **`ipd migrate`**
    - Upgrades a legacy `.ipd/` layout (`.ipd/raw/`, `.ipd/raws/`, `.ipd/ideas/`, `.ipd/plans/`, `.ipd/docs/`) to stage-ordered subfolders (`00_raws/`, `10_ideas/`, `20_plans/`, `30_decisions/`, `40_docs/`), cleans up leftover legacy directories even when already on `"layout": "staged"`, updates `.ipd/config.json` to `"layout": "staged"`, and regenerates `.ipd/index.json`, `.ipd/log.md`, and `.ipd/30_decisions/index.md`. Aborts with exit code `2` (`MIGRATE_CONFLICT`) before mutating disk if destination paths collide, and is idempotent when already staged with no leftover legacy directories.
13. **`ipd search [--query "<text>"] [--status <state>] [--tag <t>] [--symptom <s>] [--parent <NNNN>] [--include-raws] [--include-docs] [--all]`**
    - Searches `index.json` / ADRs / work items by text, status, tag, symptom, or parent ID. When `--include-raws`, `--include-docs`, or `--all` is passed (without structured item/ADR filters), also searches freeform `.md`/`.txt` files in `.ipd/00_raws/` and `.ipd/40_docs/`.
14. **`ipd update [--check] [--pre] [--version <tag>] [--force]`**
    - Checks GitHub Releases API (`releases/latest`, `/releases?per_page=20` with `--pre`, or `/releases/tags/<tag>` with `--version`), compares versions using semantic version ordering (`latest > current`), returns `latest_version` normalized without a leading `v` prefix (matching `current_version`, while preserving the raw Git tag in `install_target`), upgrades the standalone `ipd` CLI via `uv tool install --force` (preferring an attached `.whl` asset, falling back to `git+https://github.com/dergachovda/ipd-framework.git@<tag>`) when an update is available or `--version`/`--force` is set, and atomically refreshes `~/.ipd/skills/ipd` and all registered harnesses in `~/.ipd/harnesses.json`.
15. **`ipd harnesses [--harnesses <list>] [--home <path>] [--source <path>] [--refresh-only] [--keep-legacy]`**
    - Materializes the bundled thin `ipd` skill into `~/.ipd/skills/ipd` (unless `--source` is overridden), writes `~/.ipd/VERSION`, installs or refreshes links/copies for Copilot, Claude Code, and Antigravity, removes legacy v1 skills unless `--keep-legacy` is passed, and updates `~/.ipd/harnesses.json` (auto-migrating any legacy local-repo `source` paths when `--refresh-only` is used).

### Data & Execution Conventions

- **Timestamps:** ISO-8601 UTC (e.g., `2026-12-20T10:42:56Z`).
- **Paths:** POSIX-normalized forward-slash paths in JSON payloads and generated files.
- **Process execution:** Arg arrays only (`subprocess` / Rust `Command`) — never shell strings, and zero Git Bash / MSYS2 runtime dependency on Windows.
- **Git neutrality:** The CLI never executes `git add` or `git commit` in target repositories.

---

## 4. Contract Verification (`tests/fixtures/`)

Golden contract tests under `tests/fixtures/` serve as the compatibility gate between the initial Python + `uv` implementation and any future Rust port. The suite verifies:

1. Exit codes (`0`, `2`, `3`, `4`) and exact `schema_version: 1` JSON envelope structure on `--json`.
2. `--dry-run` non-mutation across all mutating commands.
3. `ipd init` idempotency, default `"local"` mode (`.git/info/exclude`), `--committed` (`.gitignore`), `--no-git`, selective scaffolding flags (`--agents`, `--spec`, `--readme`, `--docs`, `--adr`), and preservation of existing `AGENTS.md`, `SPEC.md`, `README.md`, and `docs/adr/`.
4. `ipd doctor` health diagnostics, `ipd version [--check]`, and `ipd help [command]`.
5. YAML frontmatter round-tripping and unified lifecycle transitions (`next-id`, `plan`, `set-status`, `close`).
6. Transient `nextid.lock` atomicity, timeout (`exit 3`), and stale-lock reporting/recovery in `ipd status`.
7. `ipd split` batch atomicity, upfront validation before ID burn, `parent`/`children` metadata, recursive splits, and `ipd close` parent-umbrella guardrail (`exit 2` with open children; success once terminal or with `--force`).
8. `ipd sync` / `sync --check` drift detection, `ipd search` filtering, and `ipd update` harness link refresh.
