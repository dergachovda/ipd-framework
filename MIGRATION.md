# Migrating from v1 (`0.4.x`) to v2 (`2.0.0`)

`ipd-framework` v2 replaces the v1 bash scripts, templates, and 4 separate skills with a standalone Python `ipd` CLI (`schema_version: 1`) and a single thin user-level `ipd` skill.

## 1. Upgrade the CLI and User-Level Skill

Run the v2 installer (requires [`uv`](https://docs.astral.sh/uv/)):

```bash
# Linux / macOS / WSL
curl -fsSL https://raw.githubusercontent.com/dergachovda/ipd-framework/main/install.sh | bash
```

```powershell
# Windows PowerShell
irm https://raw.githubusercontent.com/dergachovda/ipd-framework/main/install.ps1 | iex
```

(Or pass `--local` / `-Local` when running from a local repository checkout.)

This installs the standalone `ipd` CLI into `~/.ipd/bin/` (`~/.ipd/tool/` env) onto `PATH`, writes `~/.ipd/VERSION`, materializes the bundled thin `ipd` skill into `~/.ipd/skills/ipd`, links it for Copilot, Claude Code, and Antigravity, removes legacy v1 skills (`init-ipd`, `ipd-upgrade`, `ipd-upgrade-repo`), and writes `~/.ipd/harnesses.json`.

## 2. Initialize v2 Metadata in an Existing Repo

In your target repository:

```bash
# Keep .ipd/ locally excluded via .git/info/exclude (v1 behavior, v2 default)
ipd init --adr

# Or opt in to tracking .ipd/ in Git (ignores only .ipd/nextid.lock)
ipd init --committed --adr
```

`ipd init` is idempotent — it preserves your existing `.ipd/nextid`, `.ipd/ideas/`, `.ipd/plans/`, `AGENTS.md`, `SPEC.md`, and `docs/adr/`.

## 3. Move ADRs and Add YAML Frontmatter

1. Move accepted ADRs from `.ipd/decisions/NNNN-*.md` into `docs/adr/NNNN-*.md` (or your configured `--adr-dir`), rename v1 `# IPD-NNNN:` headings to `# ADR-NNNN:`, and strip any IPD workflow/tracker references so `docs/adr/` stays IPD-agnostic.
2. Add YAML frontmatter to existing ideas, plans, and ADRs so `ipd` can parse and index them deterministically:
   - **Ideas / Plans:** `id`, `kind` (`"idea"` | `"plan"`), `status` (`"idea"` | `"planned"` | `"in_progress"` | `"implemented"` | `"dropped"` | `"rejected"` | `"wont_fix"`), `title`, `created`, `updated` (plus optional `parent`, `children`, `tags`, `reason`).
   - **ADRs:** `id`, `status` (`"accepted"` | `"superseded"`), `title`, `created`, `tags`, `symptoms`, `verification`, `spec_impact` (`"none"` | `"minor"` | `"breaking"`), plus optional `supersedes` / `superseded_by`.

## 4. Remove Obsolete v1 Repo Files

Once v2 frontmatter is in place, delete v1-only artifacts from `.ipd/`:

- `.ipd/AGENTS.md`
- `.ipd/scripts/`
- `.ipd/.sessions/`
- `.ipd/.version`
- `0000-template.md` stubs under `.ipd/ideas/`, `.ipd/plans/`, and `.ipd/decisions/`
- Any IPD workflow or skill references in the repository root `AGENTS.md` (so only the user's installed harness knows the `ipd` skill)

## 5. Regenerate Index & Verify Health

```bash
ipd sync
ipd doctor
```

`ipd sync` rebuilds `.ipd/index.json`, `.ipd/log.md`, and `docs/adr/index.md` from YAML frontmatter. `ipd doctor` verifies `.ipd/` integrity, Git ignore/exclude hygiene, `AGENTS.md` / `SPEC.md` / `README.md` / `docs/adr/`, `AGENTS.md` doc references, and `docs/adr/index.md`.
