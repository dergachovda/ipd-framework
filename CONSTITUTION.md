# CONSTITUTION.md — ipd-framework

This document defines the core concept, non-negotiable architectural principles, layer responsibilities, and tooling strategy for `ipd-framework` (v2+). For the concrete CLI/JSON contract and storage schema, see [SPEC.md](SPEC.md).

---

## 1. Purpose & Core Concept (IPD + SDD)

`ipd-framework` combines **IPD** (**Ideas → Plans → Decisions**) with **Spec-Driven Development (SDD)**:

- Every piece of work follows a three-stage lifecycle (`Idea → Plan → Decision/ADR`) linked by **one atomic, monotonic, never-reused `NNNN` ID** claimed at idea creation.
- **Composable Decomposition:** Oversized ideas or plans can be split into smaller, independently deliverable child items. Each child receives its own standard monotonic `NNNN` ID linked via `parent` / `children` metadata while the parent remains an open umbrella until its children reach terminal states.
- **System Truth** (`SPEC.md`) holds the **current verified behavior** of the repository.
- **Decision History** (`docs/adr/`) holds **immutable architectural rationale** (why a choice was made, alternatives considered, learnings).
- **Workflow Tracker** (`.ipd/`) holds **in-flight work items** (ideas, plans), the atomic counter, and a generated index.

---

## 2. Non-Negotiable Architectural Principles (Inversion of Control)

1. **IPD-Agnostic Target Repositories:** Target repositories contain only `AGENTS.md`, `SPEC.md`, and `docs/adr/`, with zero references to IPD engine internals or session tracking.
2. **On-Demand Process Injection:** Workflow execution is triggered explicitly via a thin user-level harness skill (5–10 lines delegating to the `ipd` CLI), never auto-run on every agent session.
3. **Single Deterministic Engine (Code > Prose):** All mechanical operations — atomic ID claiming, decomposition, file locking, index rebuild, status transitions, search, self-update, and harness linking — live in the standalone `ipd` CLI. LLMs own synthesis and reasoning; deterministic code owns state integrity.
4. **Derived Index Only:** `.ipd/log.md` and `.ipd/index.json` are generated from item metadata — never hand-maintained.
5. **MCP Deferred:** The CLI + JSON contract is the canonical local boundary. Any future MCP server must be a thin wrapper over the same `ipd` CLI.
6. **Immutable & Crash-Safe History:** Never delete or move ideas, plans, or ADRs. Abandoned items use explicit terminal states (`Dropped`, `Rejected`, `Won't Fix`), and reversed decisions use ADR supersession. Ephemeral locks (`nextid.lock`) and `.sessions/` claims must support crash recovery.
7. **Flat IDs with Explicit Decomposition:** Keep canonical `NNNN` IDs flat and monotonic (never sub-IDs such as `NNNN.1`). Express hierarchy exclusively through `parent` / `children` metadata so commits (`[NNNN]: ...`), filenames, and recursive splits remain uniform.

---

## 3. Layering & Responsibility Split

| Layer | Artifact | Location | Git |
|---|---|---|---|
| **System Truth (SDD)** | `AGENTS.md`, `SPEC.md` | Target repo | Committed |
| **Decision History** | Final ADRs (`docs/adr/`) | Target repo | Committed |
| **Tracker & Work Items** | Ideas, Plans, `log.md`, `index.json`, `nextid`, `config.json` | Target repo (`.ipd/`) | Committed (multi-PC continuity) |
| **Ephemeral State** | `.sessions/`, `nextid.lock` | Target repo (`.ipd/`) | `.gitignore` |
| **Execution Engine** | `ipd` CLI | User-level / `ipd-framework` | Not in target repo |
| **Harness Adapter** | Thin `ipd` skill | User-level per harness (Antigravity, Claude Code, Copilot) | Not in target repo |

### Role Boundaries

- **Human / Owner:** Architectural sign-off, explicit commit approval, and release decisions.
- **LLM Agent:** Scoping ideas and plans, proposing how oversized ideas/plans should be decomposed into cohesive child items, writing implementation code, authoring ADR rationale and learnings, and keeping `SPEC.md` accurate when `spec_impact` is `minor` or `breaking`.
- **`ipd` CLI:** Atomic ID claiming, batch ID allocation and `parent`/`children` linking (`ipd split`), parent-closure guardrails, file locking, stub creation, status updates, `index.json`/`log.md` generation, crash-recovery diagnostics, self-update, and harness symlink/copy management.

---

## 4. Tooling & Delivery Strategy

- **Python + `uv` First → Rust Port Later:** Build the v2 CLI first in Python + `uv` behind the strict `schema_version: 1` CLI/JSON contract in [SPEC.md](SPEC.md), backed by golden contract tests (`tests/fixtures/`). A future Rust port (`x86_64-unknown-linux-gnu`, `aarch64-apple-darwin`, `x86_64-pc-windows-msvc` via GitHub Actions) must pass the identical golden test suite.
- **Cross-Platform Runtime Rules:** Never invoke commands via shell strings — use `subprocess` / Rust `Command` arg arrays only. Normalize all paths as POSIX, format all timestamps as ISO-8601 UTC, and refresh harness links atomically (`ln -sfn`) with a copy fallback for Windows/WSL.
- **Self-Update:** `ipd update` checks the GitHub Releases API (`releases/latest`), verifies a clean `git status` when updating a local clone, updates the binary/package, and refreshes registered harnesses from `~/.config/ipd/harnesses.json`.

---

## 5. Governance & Conventions

- **Document Split:** `CONSTITUTION.md` defines enduring principles, concept, and responsibilities; [SPEC.md](SPEC.md) defines the concrete, testable CLI/JSON contract and storage schema.
- **Breaking Changes:** Breaking architectural or contract changes require an ADR with `spec_impact: breaking` and an explicit `schema_version` update.
- **Git Discipline:** Never commit without explicit owner approval. Stage changes with `git add`, summarize, and wait. Use commit format `[NNNN]: short description` (1–7 words, lowercase, no full stop).
