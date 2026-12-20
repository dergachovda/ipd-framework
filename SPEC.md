# SPEC.md — ipd-framework v2 CLI & Storage Contract

**Schema Version:** `1`
**Status:** Draft (Target v2 Contract — current `src/` ships v1 `0.4.0`)
**Constitution:** [CONSTITUTION.md](CONSTITUTION.md)

---

## 1. Storage & Git Contract

### Target Repository Layout

- **IPD-agnostic project truth (committed):**
  - `AGENTS.md`
  - `SPEC.md` (optional, created when `ipd init --with-spec` is passed)
  - `docs/adr/` (default ADR directory; configurable via `--adr-dir <path>`)
- **Tracker & work items (`.ipd/`, committed for multi-PC continuity):**
  - `.ipd/config.json` — stores `schema_version` (`1`) and `adr_dir`
  - `.ipd/nextid` — plain-text monotonic counter
  - `.ipd/index.json` — machine-readable work-item index
  - `.ipd/log.md` — derived markdown index generated from metadata / `index.json`
  - `.ipd/ideas/` — idea stubs and specifications
  - `.ipd/plans/` — implementation plans
- **Ephemeral state (`.ipd/`, `.gitignore`d):**
  - `.ipd/.sessions/` — active session claim files
  - `.ipd/nextid.lock` — transient lock file

> Ignoring only `.ipd/.sessions/` and `.ipd/nextid.lock` resolves the v1 conflict where `.ipd/` was excluded while rules required staging `.ipd/nextid`.

### User-Level Configuration

- `~/.config/ipd/harnesses.json` — registry of connected agent harnesses (Antigravity, Claude Code, Copilot) whose thin skill links are refreshed by `ipd update`.

---

## 2. Identifiers, Lifecycle States & Metadata

### Canonical ID

- **Format:** 4-digit zero-padded monotonic integer `NNNN` (`0000` is reserved; IDs are never reused).
- Unifies v1 `NNNN`, `PLAN-NNNN`, and `IPD-NNNN` drift into one canonical `NNNN` identifier.

### Lifecycle States

| Artifact | Valid States |
|---|---|
| **Idea** | `Idea`, `Planned`, `Implemented`, `Dropped`, `Rejected`, `Won't Fix` |
| **Plan** | `Draft`, `In Progress`, `Implemented`, `Dropped`, `Rejected`, `Won't Fix` |
| **ADR** | `Accepted`, `Superseded` (with `supersedes` / `superseded_by` `NNNN` reference) |

### Structured ADR & Spec-Bridge Metadata

- ADRs include structured lookup fields for search and triage: `Tags`, `Symptoms`, and `Verification`.
- Optional `spec_impact: none | minor | breaking` bridges immutable ADR rationale (`docs/adr/`) with living system truth (`SPEC.md`).

### Decomposition (`parent` / `children`)

- **Flat child IDs:** Every child item receives a standard monotonic `NNNN` ID (never hierarchical sub-IDs).
- **Metadata links:** Each child records `parent: <NNNN>`, and the parent records `children: [<NNNN>, ...]`. Recursive splitting is supported; dependency cycles are rejected with exit code `2`.
- **Parent umbrella lifecycle:** After decomposition, the parent remains open (`Planned` / `In Progress`) tracking child progress in `index.json` and generated `log.md`.
- **Closure guardrail:** `ipd close <parent>` requires all children to be in a terminal state (`Implemented`, `Dropped`, `Rejected`, `Won't Fix`), unless `--force` is passed. Attempting to close a parent with open children without `--force` returns exit code `2` (state conflict, e.g., `OPEN_CHILDREN`).

### Crash Recovery

- `ipd status` inspects `.ipd/.sessions/` and `.ipd/nextid.lock` and reports `stale_locks` so interrupted sessions can be diagnosed and cleared safely.
- Lock acquisition timeouts exit with code `3`.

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

- **`ipd init [--adr-dir <path>] [--with-spec]`**
  - Idempotent repository setup. Creates `.ipd/config.json` (`schema_version: 1`), `.ipd/nextid`, `.ipd/index.json`, `.ipd/log.md`, and `.gitignore` rules for `.sessions/` and `nextid.lock`.
  - Preserves existing `AGENTS.md`, `SPEC.md`, and `docs/adr/`.
- **`ipd status`**
  - Returns `next_id`, `active_sessions`, `open_plans` (including parent/child decomposition progress when children exist), and `stale_locks`.
- **`ipd next-id <slug> --title "<text>" [--claim-session]`**
  - Atomically claims the next `NNNN` under lock, creates the idea stub in `.ipd/ideas/`, updates `index.json`/`log.md`, and optionally writes `.ipd/.sessions/<NNNN>`.
- **`ipd split <NNNN> --child "<slug>:<title>" [--child ...] [--kind idea|plan] [--from-json <path|->] [--claim-session]`**
  - Validates that parent `<NNNN>` exists and is not in a terminal state, and validates all child specs up front (exits with code `2` on invalid input or state conflict before touching `.ipd/nextid`).
  - Acquires `.ipd/nextid.lock` once to atomically allocate all child `NNNN` IDs in a single batch (all-or-nothing).
  - Creates child stubs in `.ipd/ideas/` (and `.ipd/plans/` when `--kind plan`) with `parent: <NNNN>`, appends child IDs to the parent's `children` list, optionally creates `.ipd/.sessions/<child>` when `--claim-session` is set, and rebuilds `index.json`/`log.md`.
  - Returns `{ "parent": "<NNNN>", "children": [...] }` in JSON `data`.
- **`ipd close <NNNN> --title "<text>" [--spec-impact none|minor|breaking] [--supersedes <NNNN>] [--force]`**
  - Enforces the parent-umbrella guardrail: if `<NNNN>` has non-terminal children and `--force` is not set, exits with code `2` (`OPEN_CHILDREN`).
  - Writes the final ADR to `adr_dir`, updates idea/plan statuses to `Implemented` (and superseded ADR status if `--supersedes` is provided), releases `.ipd/.sessions/<NNNN>`, and rebuilds `index.json`/`log.md`.
- **`ipd update [--check] [--version <tag>] [--force]`**
  - Checks GitHub Releases API (`releases/latest`), verifies clean `git status` if updating a local clone, updates the binary/package, and atomically refreshes symlinks (`ln -sfn`, copy fallback on Windows/WSL) for harnesses in `~/.config/ipd/harnesses.json`.

### Data & Execution Conventions

- **Timestamps:** ISO-8601 UTC (e.g., `2026-12-20T10:42:56Z`).
- **Paths:** POSIX-normalized forward-slash paths in JSON payloads and generated files.
- **Process execution:** Arg arrays only (`subprocess` / Rust `Command`) — never shell strings.

---

## 4. Contract Verification (`tests/fixtures/`)

Golden contract tests under `tests/fixtures/` serve as the compatibility gate between the initial Python + `uv` implementation and any future Rust port. The suite verifies:

1. Exit codes (`0`, `2`, `3`, `4`) and exact `schema_version: 1` JSON envelope structure on `--json`.
2. `--dry-run` non-mutation across mutating commands.
3. Idempotency of `ipd init` and preservation of existing `AGENTS.md`, `SPEC.md`, and `docs/adr/`.
4. Atomic lock safety of `ipd next-id` and timeout behavior (`exit 3`).
5. Deterministic `index.json` and `log.md` regeneration on `ipd close` (including `--spec-impact` and `--supersedes`).
6. Safe release check and harness link refresh behavior on `ipd update`.
7. `ipd split` atomic batch allocation, upfront validation before ID burn, `parent`/`children` metadata linking, recursive splits, `--dry-run`, and `ipd close` parent-umbrella guardrail (`exit 2` with open children; success once terminal or with `--force`).
