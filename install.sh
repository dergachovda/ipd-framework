#!/usr/bin/env bash
# install.sh — install the standalone ipd CLI and thin user-level ipd skill
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v uv >/dev/null 2>&1; then
  echo "Error: 'uv' is required to install ipd-framework v2. See https://docs.astral.sh/uv/" >&2
  exit 1
fi

uv tool install --force "$SCRIPT_DIR"
uv run --project "$SCRIPT_DIR" python -m ipd.harnesses --source "$SCRIPT_DIR/src/skills/ipd" "$@"

echo ""
echo "Installed ipd CLI and thin 'ipd' skill."
echo "Harness registry: ~/.ipd/harnesses.json"
echo "Run 'ipd help' to inspect available commands."
