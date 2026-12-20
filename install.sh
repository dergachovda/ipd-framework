#!/usr/bin/env bash
# install.sh — deploy the ipd-framework skills to Copilot CLI and Claude Code
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# init-ipd skill — scaffolds .ipd/ into a repo (one-shot setup)
INIT_DEST="$HOME/.copilot/skills/init-ipd"
mkdir -p "$INIT_DEST"
cp "$SCRIPT_DIR/src/skills/init-ipd/SKILL.md" "$INIT_DEST/SKILL.md"
cp "$SCRIPT_DIR/src/skills/init-ipd/init-ipd.sh" "$INIT_DEST/init-ipd.sh"
chmod +x "$INIT_DEST/init-ipd.sh"

# ipd skill — runtime router; surfaces gitignored ./.ipd/ to agents
IPD_DEST="$HOME/.copilot/skills/ipd"
mkdir -p "$IPD_DEST"
cp "$SCRIPT_DIR/src/skills/ipd/SKILL.md" "$IPD_DEST/SKILL.md"

# ipd-upgrade skill — upgrade globally installed skills and scripts
UPGRADE_DEST="$HOME/.copilot/skills/ipd-upgrade"
mkdir -p "$UPGRADE_DEST"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade/SKILL.md" "$UPGRADE_DEST/SKILL.md"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade/ipd-upgrade.sh" "$UPGRADE_DEST/ipd-upgrade.sh"
chmod +x "$UPGRADE_DEST/ipd-upgrade.sh"

# ipd-upgrade-repo skill — upgrade scaffolded .ipd/ files in a repo
UPGRADE_REPO_DEST="$HOME/.copilot/skills/ipd-upgrade-repo"
mkdir -p "$UPGRADE_REPO_DEST"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade-repo/SKILL.md" "$UPGRADE_REPO_DEST/SKILL.md"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade-repo/ipd-upgrade-repo.sh" "$UPGRADE_REPO_DEST/ipd-upgrade-repo.sh"
chmod +x "$UPGRADE_REPO_DEST/ipd-upgrade-repo.sh"

# Claude Code skills — use the same portable SKILL.md sources
CLAUDE_INIT_DEST="$HOME/.claude/skills/init-ipd"
mkdir -p "$CLAUDE_INIT_DEST"
cp "$SCRIPT_DIR/src/skills/init-ipd/SKILL.md" "$CLAUDE_INIT_DEST/SKILL.md"
cp "$SCRIPT_DIR/src/skills/init-ipd/init-ipd.sh" "$CLAUDE_INIT_DEST/init-ipd.sh"
chmod +x "$CLAUDE_INIT_DEST/init-ipd.sh"

CLAUDE_IPD_DEST="$HOME/.claude/skills/ipd"
mkdir -p "$CLAUDE_IPD_DEST"
cp "$SCRIPT_DIR/src/skills/ipd/SKILL.md" "$CLAUDE_IPD_DEST/SKILL.md"

CLAUDE_UPGRADE_DEST="$HOME/.claude/skills/ipd-upgrade"
mkdir -p "$CLAUDE_UPGRADE_DEST"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade/SKILL.md" "$CLAUDE_UPGRADE_DEST/SKILL.md"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade/ipd-upgrade.sh" "$CLAUDE_UPGRADE_DEST/ipd-upgrade.sh"
chmod +x "$CLAUDE_UPGRADE_DEST/ipd-upgrade.sh"

CLAUDE_UPGRADE_REPO_DEST="$HOME/.claude/skills/ipd-upgrade-repo"
mkdir -p "$CLAUDE_UPGRADE_REPO_DEST"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade-repo/SKILL.md" "$CLAUDE_UPGRADE_REPO_DEST/SKILL.md"
cp "$SCRIPT_DIR/src/skills/ipd-upgrade-repo/ipd-upgrade-repo.sh" "$CLAUDE_UPGRADE_REPO_DEST/ipd-upgrade-repo.sh"
chmod +x "$CLAUDE_UPGRADE_REPO_DEST/ipd-upgrade-repo.sh"

# Also install the scripts to ~/.ipd-framework/scripts/ so the skill wrapper can find them
SCRIPTS_DEST="$HOME/.ipd-framework/scripts"
mkdir -p "$SCRIPTS_DEST"
cp "$SCRIPT_DIR/src/scripts/init-ipd.sh" "$SCRIPTS_DEST/init-ipd.sh"
cp "$SCRIPT_DIR/src/scripts/get-next-ipd-id.sh" "$SCRIPTS_DEST/get-next-ipd-id.sh"
cp "$SCRIPT_DIR/src/scripts/session-status.sh" "$SCRIPTS_DEST/session-status.sh"
cp "$SCRIPT_DIR/src/scripts/check-latest-github-version.sh" "$SCRIPTS_DEST/check-latest-github-version.sh"
chmod +x "$SCRIPTS_DEST/"*.sh

# Copy templates
TEMPLATES_DEST="$HOME/.ipd-framework/templates"
mkdir -p "$TEMPLATES_DEST"
cp "$SCRIPT_DIR/src/templates/"* "$TEMPLATES_DEST/"

# Record the installed version
VERSION_FILE="$HOME/.ipd-framework/VERSION"
cp "$SCRIPT_DIR/VERSION" "$VERSION_FILE"

echo ""
echo "✅ ipd-framework skills installed."
echo "   Skills:    $INIT_DEST"
echo "             $IPD_DEST"
echo "             $UPGRADE_DEST"
echo "             $UPGRADE_REPO_DEST"
echo "   Claude:    $CLAUDE_INIT_DEST"
echo "             $CLAUDE_IPD_DEST"
echo "             $CLAUDE_UPGRADE_DEST"
echo "             $CLAUDE_UPGRADE_REPO_DEST"
echo "   Scripts:   $SCRIPTS_DEST"
echo "   Templates: $TEMPLATES_DEST"
echo "   Version:   $VERSION_FILE"
echo ""
echo "Open a repo and run: init-ipd   (one-time setup)"
echo "Then operate with Copilot: /ipd <new|plan|work|done|status|help>"
echo "To upgrade in the future: ipd-upgrade (global skills) or ipd-upgrade-repo (repo files)"
echo "Or use the installed skills from Claude Code."
