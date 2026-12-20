#!/usr/bin/env bash
# check-latest-github-version.sh — fetch the latest ipd-framework VERSION from GitHub
#
# Usage: bash check-latest-github-version.sh [--owner <owner>] [--repo <repo>]
#        Outputs: <version> (semantic version, e.g. 0.4.0)
#                 or "error: <reason>" on failure
#
# Supports offline mode: if curl/network fails, outputs nothing (agent should skip upgrade)
# Requires: curl, jq (optional; also works with grep for raw text)

set -euo pipefail

OWNER="${1:-dergachovda}"
REPO="${2:-ipd-framework}"

# Try GitHub Releases API first (most reliable)
if command -v curl &>/dev/null; then
  LATEST_JSON=$(curl -s "https://api.github.com/repos/${OWNER}/${REPO}/releases/latest" 2>/dev/null || true)
  
  if [[ -n "$LATEST_JSON" ]] && echo "$LATEST_JSON" | grep -q '"tag_name"'; then
    # jq if available, else grep
    if command -v jq &>/dev/null; then
      TAG=$(echo "$LATEST_JSON" | jq -r '.tag_name' 2>/dev/null || true)
    else
      TAG=$(echo "$LATEST_JSON" | grep -o '"tag_name":"[^"]*' | cut -d'"' -f4 || true)
    fi
    
    # Strip 'v' prefix if present
    VERSION="${TAG#v}"
    
    if [[ -n "$VERSION" && "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
      echo "$VERSION"
      exit 0
    fi
  fi
  
  # Fallback: try raw VERSION file from main branch
  VERSION=$(curl -s "https://raw.githubusercontent.com/${OWNER}/${REPO}/main/VERSION" 2>/dev/null || true)
  if [[ -n "$VERSION" && "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "$VERSION"
    exit 0
  fi
fi

# Offline or network failure — output nothing (agent detects empty output)
exit 0
