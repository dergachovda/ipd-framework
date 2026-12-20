---
id: "0016"
status: "accepted"
title: "Fix Windows PowerShell 5.1 install.ps1 compatibility"
created: "2026-12-20T18:23:28Z"
tags: []
symptoms: []
verification: []
spec_impact: "none"
---

# ADR-0016: Fix Windows PowerShell 5.1 install.ps1 compatibility

## Context

Live end-to-end testing of `v2.0.1` on Windows PowerShell 5.1 uncovered two failures in `install.ps1`:
1. `install.ps1` had a UTF-8 BOM (`\xef\xbb\xbf`) and an em-dash (`—`) on line 1, causing `irm .../install.ps1 | iex` to fail with a `ParseException` (`AmpersandNotAllowed` and `Unexpected attribute 'CmdletBinding'`).
2. `install.ps1` invoked native `uv` commands while `$ErrorActionPreference = "Stop"`, causing PowerShell 5.1 to throw a terminating `NativeCommandError` whenever `uv` wrote to `stderr` (such as `uv tool uninstall ipd-framework` when not installed).

Separately, `ipd update` (`src/ipd/commands/update_cmd.py`) emitted bash syntax for `CLI_UPGRADE_LOCKED` only because the test shell inherited `MSYSTEM=UCRT64` from Git Bash; when `MSYSTEM` is unset, `update_cmd.py` already emits PowerShell syntax.

## Decision

- Keep `install.ps1` as UTF-8 without BOM and pure ASCII (replacing the em-dash on line 1 with `-`), and use `return` instead of `exit 0` for `-Help` so `irm ... | iex` does not terminate an interactive session.
- Add an `Invoke-Native` helper in `install.ps1` that temporarily sets `$ErrorActionPreference = "Continue"` around native `uv` and `ipd` calls, capturing `$LASTEXITCODE` safely.
- Add a regression test (`test_install_ps1_no_bom_ascii_and_parses_cleanly`) in `tests/test_harnesses.py` to enforce no BOM, pure ASCII, and clean PowerShell 5.1 parsing/execution.
- Leave `src/ipd/commands/update_cmd.py` unchanged because its `MSYSTEM` branch is intentional.

## Consequences

- `irm https://raw.githubusercontent.com/dergachovda/ipd-framework/main/install.ps1 | iex` and direct `-File .\install.ps1` execution work reliably in Windows PowerShell 5.1.
- Any future non-ASCII characters or UTF-8 BOM added to `install.ps1` will fail `pytest`.

## Learnings

- Windows PowerShell 5.1 `Invoke-Expression` breaks on UTF-8 BOMs when combined with top-level `[CmdletBinding()] param(...)`, and `$ErrorActionPreference = "Stop"` turns native command `stderr` output into terminating `NativeCommandError` exceptions even with `2>$null`.
