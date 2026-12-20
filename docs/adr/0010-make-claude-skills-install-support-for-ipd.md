---
id: "0010"
status: "accepted"
title: "Make Claude skills install support for IPD"
created: "2026-09-15T00:00:00Z"
tags: ["claude", "installer", "skills"]
symptoms: ["install.sh only deployed skills to ~/.copilot/skills/"]
verification: ["dual Copilot and Claude installation verified"]
spec_impact: "none"
---

# ADR-0010: Make Claude skills install support for IPD

**Date:** 2026-09-15
**Status:** Accepted

## Context

The framework installer previously deployed the `init-ipd` and `ipd` skills only
to `~/.copilot/skills/`, leaving Claude Code users without the workflow unless
they copied the skill files manually.

## Decision

Install both existing IPD skills into `~/.claude/skills/` in addition to the
existing Copilot CLI destinations. Keep the shared scripts and templates in
`~/.ipd-framework/`, preserve unrelated skills, and document the dual-agent
installation behavior.

## Alternatives Considered

- **Separate Claude-only installer** — rejected because it would duplicate
  installation logic and allow the two installation paths to drift.
- **Copy skills only when Claude is detected** — rejected because installation
  should not depend on Claude Code being installed and the destination is
  harmless to create.
- **Use a project-local `.claude/skills/` directory** — rejected because this
  installer provides user-wide framework skills rather than repository-specific
  workflow customization.

## Consequences

One installer command now supports both Copilot CLI and Claude Code. Existing
Copilot behavior is unchanged, unrelated Claude skills are preserved, and
rerunning the installer refreshes only the framework-owned skill files.

## Learnings

Claude Code uses the same directory-plus-`SKILL.md` skill layout as the
framework's existing sources, so no Claude-specific skill-content fork is
needed.
