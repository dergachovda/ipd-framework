#!/usr/bin/env bash
# ipd-upgrade.sh — upgrade globally installed ipd-framework skills and scripts
set -euo pipefail

# Parse arguments
OWNER="dergachovda"
REPO="ipd-framework"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --owner) OWNER="$2"; shift 2 ;;
    --repo) REPO="$2"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

FRAMEWORK_DIR="$HOME/.ipd-framework"
INSTALLED_VERSION_FILE="$FRAMEWORK_DIR/VERSION"

# Check if framework is installed
if [[ ! -f "$INSTALLED_VERSION_FILE" ]]; then
  echo "❌ ipd-framework not found at $FRAMEWORK_DIR"
  echo "   Run 'init-ipd' first to bootstrap a repo, or install the framework from https://github.com/$OWNER/$REPO"
  exit 1
fi

INSTALLED_VERSION=$(cat "$INSTALLED_VERSION_FILE" | tr -d '[:space:]')
echo "Current installed version: $INSTALLED_VERSION"

# Fetch the latest version from GitHub
LATEST_VERSION=$(bash "$FRAMEWORK_DIR/scripts/check-latest-github-version.sh" "$OWNER" "$REPO" 2>/dev/null || true)

if [[ -z "$LATEST_VERSION" ]]; then
  echo "⚠️  Could not check GitHub for updates (network unavailable or repo unreachable)."
  exit 0
fi

echo "Latest available version:  $LATEST_VERSION"

# Compare versions
if [[ "$INSTALLED_VERSION" == "$LATEST_VERSION" ]]; then
  echo "✅ Already up to date."
  exit 0
fi

# Simple semantic version comparison (assumes X.Y.Z format)
compare_versions() {
  local v1="$1" v2="$2"
  local IFS=.
  local i ver1=($v1) ver2=($v2)
  for ((i=0; i<${#ver1[@]} || i<${#ver2[@]}; i++)); do
    local num1=${ver1[i]:-0}
    local num2=${ver2[i]:-0}
    if ((num1 > num2)); then return 1; fi
    if ((num1 < num2)); then return 0; fi
  done
  return 1  # equal
}

if ! compare_versions "$INSTALLED_VERSION" "$LATEST_VERSION"; then
  echo "⚠️  Installed version is newer than latest release (development version?)."
  echo "   Skipping upgrade."
  exit 0
fi

# Download and run the latest install script
echo ""
echo "Upgrading ipd-framework from $INSTALLED_VERSION to $LATEST_VERSION..."
echo ""

TEMP_DIR=$(mktemp -d)
trap "rm -rf $TEMP_DIR" EXIT

# Download install.sh
INSTALL_URL="https://raw.githubusercontent.com/$OWNER/$REPO/main/install.sh"
echo "Downloading $INSTALL_URL..."
if ! curl -fsSL "$INSTALL_URL" -o "$TEMP_DIR/install.sh"; then
  echo "❌ Failed to download install script."
  exit 1
fi

chmod +x "$TEMP_DIR/install.sh"

# Also download the VERSION file to verify
VERSION_URL="https://raw.githubusercontent.com/$OWNER/$REPO/main/VERSION"
if curl -fsSL "$VERSION_URL" -o "$TEMP_DIR/VERSION"; then
  REMOTE_VERSION=$(cat "$TEMP_DIR/VERSION" | tr -d '[:space:]')
  if [[ "$REMOTE_VERSION" != "$LATEST_VERSION" ]]; then
    echo "⚠️  VERSION file mismatch; proceeding anyway."
  fi
fi

# Run the install script from the temp directory
cd "$TEMP_DIR"
bash install.sh

# Update the installed version
echo "$LATEST_VERSION" > "$INSTALLED_VERSION_FILE"

echo ""
echo "✅ ipd-framework upgraded to $LATEST_VERSION"
echo "   Skills:   ~/.copilot/skills/ and ~/.claude/skills/"
echo "   Scripts:  ~/.ipd-framework/scripts/"
echo "   Templates: ~/.ipd-framework/templates/"
echo ""
echo "Next: Run 'ipd-upgrade-repo' to update scaffolded .ipd/ folders in any repos."
