#!/usr/bin/env bash
# ipd-upgrade-repo.sh — upgrade scaffolded .ipd/ or ipd/ files in the current repo
set -euo pipefail

# Detect which folder exists
IPD_DIR=""
for dir in .ipd ipd; do
  if [[ -f "$dir/AGENTS.md" ]]; then
    IPD_DIR="$dir"
    break
  fi
done

if [[ -z "$IPD_DIR" ]]; then
  echo "❌ Neither .ipd/ nor ipd/ found in the current repo."
  echo "   Run 'init-ipd' first to scaffold the workflow."
  exit 1
fi

echo "Detected: $IPD_DIR/"

FRAMEWORK_DIR="$HOME/.ipd-framework"
REPO_VERSION_FILE="$IPD_DIR/.version"

# Get installed repo version (if it exists)
REPO_VERSION=""
if [[ -f "$REPO_VERSION_FILE" ]]; then
  REPO_VERSION=$(cat "$REPO_VERSION_FILE" | tr -d '[:space:]')
fi

if [[ -z "$REPO_VERSION" ]]; then
  echo "⚠️  No version info in $IPD_DIR/.version (legacy scaffold?)"
  echo "   Assuming version 0.0.0"
  REPO_VERSION="0.0.0"
fi

echo "Current scaffold version: $REPO_VERSION"

# Get the framework version (from global install or VERSION file if available)
if [[ -f "$FRAMEWORK_DIR/VERSION" ]]; then
  FRAMEWORK_VERSION=$(cat "$FRAMEWORK_DIR/VERSION" | tr -d '[:space:]')
else
  # Try to fetch from GitHub
  FRAMEWORK_VERSION=$(bash "$FRAMEWORK_DIR/scripts/check-latest-github-version.sh" 2>/dev/null || true)
fi

if [[ -z "$FRAMEWORK_VERSION" ]]; then
  echo "⚠️  Could not determine framework version (network unavailable?)"
  exit 1
fi

echo "Framework version:        $FRAMEWORK_VERSION"

# Compare versions
if [[ "$REPO_VERSION" == "$FRAMEWORK_VERSION" ]]; then
  echo "✅ Scaffold is already up to date."
  exit 0
fi

echo ""
echo "Upgrading scaffold from $REPO_VERSION to $FRAMEWORK_VERSION..."
echo ""

# Check for local edits before updating
backup_if_modified() {
  local file="$1"
  local backup_file="${file}.backup"
  
  if [[ ! -f "$file" ]]; then
    return 0
  fi
  
  # Simple heuristic: if the file size differs significantly from a fresh download,
  # it might have been edited. For now, we'll warn if a backup doesn't exist.
  if [[ -f "$backup_file" ]]; then
    echo "⚠️  Backup exists for $file — skipping (manually resolve first)"
    return 1
  fi
  
  echo "⚠️  Creating backup: $file → $backup_file"
  cp "$file" "$backup_file"
  return 0
}

# Download latest templates, scripts, AGENTS.md from GitHub
REPO="ipd-framework"
OWNER="dergachovda"

TEMP_DIR=$(mktemp -d)
trap "rm -rf $TEMP_DIR" EXIT

echo "Downloading latest framework files..."

# Download AGENTS.md template
AGENTS_URL="https://raw.githubusercontent.com/$OWNER/$REPO/main/src/templates/AGENTS.md"
if ! curl -fsSL "$AGENTS_URL" -o "$TEMP_DIR/AGENTS.md"; then
  echo "❌ Failed to download AGENTS.md template"
  exit 1
fi

# Download template files (0000-template.md for ideas, plans, decisions)
for type in idea plan decision; do
  TEMPLATE_URL="https://raw.githubusercontent.com/$OWNER/$REPO/main/src/templates/${type}.md"
  if ! curl -fsSL "$TEMPLATE_URL" -o "$TEMP_DIR/0000-${type}.md"; then
    echo "❌ Failed to download $type template"
    exit 1
  fi
done

# Download scripts (get-next-ipd-id.sh, session-status.sh)
mkdir -p "$TEMP_DIR/scripts"
for script in get-next-ipd-id.sh session-status.sh; do
  SCRIPT_URL="https://raw.githubusercontent.com/$OWNER/$REPO/main/src/scripts/$script"
  if ! curl -fsSL "$SCRIPT_URL" -o "$TEMP_DIR/scripts/$script"; then
    echo "❌ Failed to download $script"
    exit 1
  fi
  chmod +x "$TEMP_DIR/scripts/$script"
done

# Backup and update AGENTS.md
backup_if_modified "$IPD_DIR/AGENTS.md"
cp "$TEMP_DIR/AGENTS.md" "$IPD_DIR/AGENTS.md"
echo "✅ Updated $IPD_DIR/AGENTS.md"

# Backup and update template files
for type in idea plan decision; do
  TEMPLATE_DIR="$IPD_DIR/${type}s"
  mkdir -p "$TEMPLATE_DIR"
  backup_if_modified "$TEMPLATE_DIR/0000-template.md"
  cp "$TEMP_DIR/0000-${type}.md" "$TEMPLATE_DIR/0000-template.md"
  echo "✅ Updated $TEMPLATE_DIR/0000-template.md"
done

# Update scripts
mkdir -p "$IPD_DIR/scripts"
for script in get-next-ipd-id.sh session-status.sh; do
  cp "$TEMP_DIR/scripts/$script" "$IPD_DIR/scripts/$script"
  chmod +x "$IPD_DIR/scripts/$script"
  echo "✅ Updated $IPD_DIR/scripts/$script"
done

# Update version
echo "$FRAMEWORK_VERSION" > "$REPO_VERSION_FILE"

echo ""
echo "✅ Scaffold upgraded to $FRAMEWORK_VERSION"
echo "   $IPD_DIR/AGENTS.md"
echo "   $IPD_DIR/scripts/"
echo "   $IPD_DIR/ideas/0000-template.md"
echo "   $IPD_DIR/plans/0000-template.md"
echo "   $IPD_DIR/decisions/0000-template.md"
echo ""
echo "Your work items (.ipd/ideas/NNNN-*.md, etc.) are untouched."
if [[ -f "$IPD_DIR/AGENTS.md.backup" ]] || [[ -f "$IPD_DIR/ideas/0000-template.md.backup" ]]; then
  echo "Backups created for any locally-edited files (*.backup)."
fi
