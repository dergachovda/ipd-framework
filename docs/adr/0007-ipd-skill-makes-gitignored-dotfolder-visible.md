---
id: "0007"
status: "accepted"
title: "ipd skill — make gitignored ./.ipd visible to agents"
created: "2026-07-27T00:00:00Z"
tags: ["skill", "copilot", "visibility"]
symptoms: ["gitignored .ipd folder invisible to agent tools"]
verification: ["copilot skill discovery in ~/.copilot/skills/ipd"]
spec_impact: "none"
---

# ADR-0007: ipd skill — make gitignored ./.ipd visible to agents

**Date:** 2026-07-27
**Status:** Accepted

## Context

The IPD workflow lives in a gitignored `./.ipd/` folder, so agents can miss the authoritative workflow spec after `init-ipd` scaffolds a repo. The runtime needs a discoverable way to surface that hidden workflow without duplicating the spec.

## Decision

Ship a dedicated `ipd` Copilot CLI skill that detects `./.ipd/AGENTS.md`, loads it as the single source of truth, and routes `/ipd <subcommand>` to the existing `.ipd/scripts/*` tooling. When `.ipd/AGENTS.md` is missing, the skill prompts the user to run `init-ipd` rather than auto-initializing.

## Alternatives Considered

- **Embed the workflow spec in the skill** — rejected because it would duplicate the authoritative `.ipd/AGENTS.md`.
- **Auto-run `init-ipd` when `.ipd/` is missing** — rejected because setup should require explicit user confirmation.
- **Add a new shell wrapper** — rejected because the workflow already has the scripts it needs and the skill should stay thin.

## Consequences

The workflow becomes directly addressable by name, which makes hidden `.ipd/` repos easier for agents to operate. The skill remains lightweight, but it depends on `.ipd/AGENTS.md` staying accurate because that file is still the source of truth.

## Learnings

The cleanest agent integration is a thin router that reads the workflow spec rather than re-encoding it. That keeps the skill maintainable and avoids drift between the runtime instructions and the repository-local workflow rules.
