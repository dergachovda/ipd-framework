---
id: "0008"
status: "accepted"
title: "Dual-folder IPD skill detection"
created: "2026-08-05T00:00:00Z"
tags: ["skill", "workdir", "posix"]
symptoms: ["unreliable .ipd detection across shells", "non-hidden ipd folder not detected"]
verification: ["POSIX for-loop detection across bash, sh, zsh"]
spec_impact: "none"
---

# ADR-0008: Dual-folder IPD skill detection

**Date:** 2026-08-05
**Status:** Accepted

## Context

The `/ipd` skill was originally designed to detect only `.ipd/` (hidden folder). However, repositories may prefer a non-hidden `ipd/` folder for better visibility. Additionally, the original detection using `test -f ./.ipd/AGENTS.md` had reliability issues and was not portable across all shells.

## Decision

Updated the `/ipd` skill to:
1. Support both `.ipd/` and `ipd/` folder naming conventions
2. Use a POSIX-compatible for-loop pattern for reliable detection
3. Capture the detected folder name (`$ipd_dir`) and use it consistently throughout all workflow steps
4. Remove the unreliable `ls | grep` alternative method

The detection now:
- Tries `.ipd/` first (maintains backward compatibility)
- Falls back to `ipd/` if `.ipd/` is not found
- Outputs `IPD_FOUND:<folder>` or `IPD_MISSING` for clear status

All subsequent workflow steps (Load spec, Session start, Command surface, etc.) now reference `$ipd_dir/` instead of hardcoded `.ipd/` paths, ensuring full compatibility with either folder naming convention.

## Alternatives Considered

- **Use conditional if-else with test:** Would be less readable and harder to maintain
- **Keep `ls | grep` alternative:** POSIX provides no ordering guarantee for `ls` output, making it unreliable when both folders exist
- **Only support `.ipd/`:** Loses flexibility and ignores user preference for non-hidden folders

## Consequences

**Easier:**
- Repositories can now use either `.ipd/` or `ipd/` naming convention
- Detection is more portable (works consistently across bash, sh, zsh)
- Documentation is clearer with explicit `$ipd_dir` references
- Future enhancements can easily support folder aliasing

**Harder:**
- Agents must capture and propagate `$ipd_dir` value through workflow steps
- Documentation contains variable placeholders instead of literal paths

**Follow-up:**
- Consider updating `init-ipd` skill to support non-hidden `ipd/` scaffolding option
- Update examples/tutorials to mention both folder naming conventions

## Learnings

1. **Folder naming conventions matter** — Hidden vs non-hidden folders serve different use cases (developer convenience vs project visibility)
2. **Shell portability requires POSIX fundamentals** — While `ls` ordering varies by implementation, POSIX-compatible constructs (for-loops, test conditions) are reliable
3. **Variable capturing at detection is critical** — Without explicit capture and propagation of discovered values, downstream steps must re-detect or hardcode, causing maintenance issues
4. **Code review catches integration gaps** — The initial implementation detected both folders but failed to update all downstream references, which was caught by structured review
