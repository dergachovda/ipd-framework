# CONSTITUTION.md — ipd-framework

This document defines the core concept, non-negotiable architectural principles, layer responsibilities, and tooling strategy for `ipd-framework` (v2+). For the concrete CLI/JSON contract and storage schema, see [SPEC.md](SPEC.md).

---

## 1. Purpose & Core Concept (IPD + SDD)

`ipd-framework` combines **IPD** (**Ideas → Plans → Decisions**) with **Spec-Driven Development (SDD)**:

- Every piece of work follows a three-stage lifecycle (`Idea → Plan → Decision/ADR`) linked by **one atomic, monotonic, never-reused `NNNN` ID** claimed at idea creation.
- **Composable Decomposition:** Oversized ideas or plans can be split into smaller, independently deliverable child items. Each child receives its own standard monotonic `NNNN` ID linked via `parent` / `children` metadata while the parent remains an open umbrella until its children reach terminal states.
- **System Truth** (`SPEC.md`) holds the **current verified behavior** of the repository.
- **Decision History** (`docs/adr/`) holds **immutable architectural rationale** (why a choice was made, alternatives considered, learnings).
- **Workflow Tracker** (`.ipd/`) holds **in-flight work items** in stage-ordered subfolders (`00_raws/`, `10_ideas/`, `20_plans/`, `30_decisions/index.md` mapping to `<adr_dir>/`, `40_docs/`), the atomic counter, and generated indices.

---

## 2. Non-Negotiable Architectural Principles (Inversion of Control)

1. **IPD-Agnostic Target Repositories:** Target repositories contain only `AGENTS.md`, `SPEC.md`, and `docs/adr/`, with zero references to IPD engine internals. IPD never prescribes target-repo Git commit formats, staging rules, or approval policies.
2. **On-Demand Process Injection (Single Thin Skill):** All workflow commands are triggered explicitly via **one** thin user-level `ipd` harness skill (5–10 lines delegating to the `ipd` CLI), collapsing v1's 4 separate skills (`init-ipd`, `ipd`, `ipd-upgrade`, `ipd-upgrade-repo`) and never auto-running on every agent session.
3. **Single Deterministic Engine (Code > Prose):** Standalone `ipd` CLI owns locking, ID allocation, decomposition, frontmatter metadata updates, lifecycle transitions, index generation, search, self-update, and harness linking. LLMs own synthesis and reasoning; deterministic code owns state integrity.
4. **Derived Index & Single Canonical Status:** `.ipd/log.md` and `.ipd/index.json` are generated from YAML frontmatter — never hand-maintained. Each work item `NNNN` has one canonical lifecycle status (`idea` → `planned` → `in_progress` → `implemented` | `dropped` | `rejected` | `wont_fix`).
5. **MCP Deferred:** The CLI + JSON contract is the canonical local boundary. Any future MCP server must be a thin wrapper over the same `ipd` CLI.
6. **Immutable Prose & Lock-Only Concurrency:** Never delete or move ideas, plans, or ADRs. ADR prose bodies are immutable (supersession updates frontmatter only). **No long-lived `.sessions/` tracking** — concurrency safety uses only a transient atomic lock (`nextid.lock`) during ID allocation with automatic stale-lock recovery; active work visibility comes from `in_progress` status in the index.
7. **Flat IDs with Explicit Decomposition:** Keep canonical `NNNN` IDs flat and monotonic (never sub-IDs such as `NNNN.1`). Express hierarchy exclusively through `parent` / `children` metadata so filenames, references, and recursive splits stay uniform.

---

## 3. Layering & Responsibility Split

| Layer | Artifact | Location | Git |
|---|---|---|---|
| **System Truth (SDD)** | `AGENTS.md`, `SPEC.md` | Target repo | Committed |
| **Decision History** | Final ADRs (`docs/adr/`) | Target repo | Committed |
| **Tracker & Work Items** | Stage folders (`00_raws`, `10_ideas`, `20_plans`, `30_decisions/index.md`, `40_docs`), `log.md`, `index.json`, `nextid`, `config.json` | Target repo (`.ipd/`) | Git-excluded by default (`.git/info/exclude`), or committed via `--committed` |
| **Ephemeral State** | `nextid.lock` | Target repo (`.ipd/`) | `.gitignore`d |
| **Execution Engine** | `ipd` CLI | User-level / `ipd-framework` | Not in target repo |
| **Harness Adapter** | Single thin `ipd` skill | User-level per harness (Antigravity, Claude Code, Copilot) | Not in target repo |

### Role Boundaries

- **Human / Owner:** Architectural sign-off, repository-level Git policy, and release decisions.
- **LLM Agent:** Scoping ideas and plans (including Verification / Acceptance Criteria), proposing decomposition into cohesive child items, writing implementation code, authoring ADR rationale and learnings, and updating `SPEC.md` when `spec_impact` is `minor` or `breaking`.
- **`ipd` CLI:** Transient locking (`nextid.lock`), atomic single/batch ID allocation, frontmatter metadata management, stub creation, lifecycle transitions, decomposition (`ipd split`), parent-closure guardrails, `index.json`/`log.md` generation & sync, health diagnostics (`ipd doctor`), version checks (`ipd version`), search, self-update, and harness link management. Never stages or commits files in target repositories.

---

## 4. Tooling & Delivery Strategy

- **Python + `uv` First → Rust Port Later:** Build the v2 CLI first in Python + `uv` behind the strict `schema_version: 1` CLI/JSON contract in [SPEC.md](SPEC.md), backed by golden contract tests (`tests/fixtures/`). A future Rust port (`x86_64-unknown-linux-gnu`, `aarch64-apple-darwin`, `x86_64-pc-windows-msvc` via GitHub Actions) must pass the identical golden test suite.
- **Cross-Platform Runtime Rules:** Zero Git Bash / MSYS2 runtime dependency on Windows. Never invoke commands via shell strings — use `subprocess` / Rust `Command` arg arrays only. Normalize all paths as POSIX, format all timestamps as ISO-8601 UTC, and refresh harness links atomically (`ln -sfn`) with a copy fallback for Windows/WSL.
- **Self-Update:** `ipd update` checks the GitHub Releases API (`releases/latest` or pre-releases with `--pre`), compares versions semantically (`latest > current`), upgrades the standalone `ipd` CLI package inside `~/.ipd/` (`~/.ipd/bin/`, `~/.ipd/tool/`) via `uv tool install --force`, and refreshes `~/.ipd/VERSION`, `~/.ipd/skills/ipd`, and registered harnesses from `~/.ipd/harnesses.json` with zero dependency on any local repository checkout.

---

## 5. Governance & Conventions

- **Document Split:** `CONSTITUTION.md` defines enduring principles, concept, and responsibilities; [SPEC.md](SPEC.md) defines the concrete, testable CLI/JSON contract and storage schema.
- **Breaking Changes:** Breaking architectural or contract changes require an ADR with `spec_impact: breaking` and an explicit `schema_version` update.
- **Git-Policy Neutrality:** IPD does not prescribe Git commit formats, staging, or approval rules for target repositories; each repository owns its Git conventions in its root `AGENTS.md` (for this repo, see [AGENTS.md](AGENTS.md)).
