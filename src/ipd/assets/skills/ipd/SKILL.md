---
name: ipd
description: Operate the IPD (Ideas -> Plans -> Decisions) workflow via the standalone ipd CLI. Use when the user invokes /ipd or asks to initialize, check, plan, split, work on, close, sync, or search IPD work items.
---

# ipd

Run `ipd --json <subcommand>` for all IPD operations (use `ipd help` or `ipd help <subcommand>` for flags).
Never hand-edit `.ipd/nextid`, `.ipd/index.json`, or `.ipd/log.md` — let `ipd` manage all state and locking.
When `ipd init` or `ipd doctor` reports `missing_recommended` or `issues`, ask the user before running selective `ipd init --agents --spec --readme --adr`.
Follow the target repository's root `AGENTS.md` for Git conventions; `ipd` never stages or commits files.
When `ipd close` is used with `--spec-impact minor` or `breaking`, update the repository's `SPEC.md` accordingly.
