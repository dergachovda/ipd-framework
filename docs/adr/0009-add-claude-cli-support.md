---
id: "0009"
status: "accepted"
title: "Add Claude CLI support"
created: "2026-09-15T00:00:00Z"
tags: ["claude", "installer", "skills"]
symptoms: ["Claude CLI users missing ipd skills"]
verification: ["install.sh and install.ps1 deploy skills to ~/.claude/skills/"]
spec_impact: "none"
---

# ADR-0009: Add Claude CLI support

**Date:** 2026-09-15
**Status:** Accepted

## Context

The framework installed its `init-ipd` and `ipd` skills only under `~/.copilot/skills/`, so Claude CLI users could not discover or invoke the same workflow without manually copying files.

## Decision

Extend both installers to deploy the two existing skill directories to `~/.claude/skills/` in addition to `~/.copilot/skills/`. Keep the shared scripts and templates under `~/.ipd-framework/`, and use idempotent directory creation plus file copies so rerunning the installer updates only the framework-owned skill paths.

## Alternatives Considered

- **Separate Claude-only installer** — rejected because it would duplicate installation logic and create platform-specific drift.
- **Automatic synchronization from the Copilot directory** — rejected because it depends on Copilot CLI installation and obscures the source of the deployed files.

## Consequences

One install command now supports both agent environments. Existing Copilot behavior is unchanged, and unrelated directories under `~/.claude/skills/` are preserved. Rerunning the installer overwrites the framework's own skill files as expected.

## Learnings

Claude CLI uses the same `SKILL.md` directory layout needed by the framework's existing skill sources, so no skill-content fork is required.
