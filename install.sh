#!/usr/bin/env bash
# install.sh — install the standalone ipd CLI into ~/.ipd/bin & ~/.ipd/tool and materialize ~/.ipd/skills/ipd
set -euo pipefail

REPO_OWNER="dergachovda"
REPO_NAME="ipd-framework"
RELEASES_API="https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/releases"
REPO_GIT_URL="https://github.com/${REPO_OWNER}/${REPO_NAME}.git"

IPD_HOME="${HOME}/.ipd"
IPD_TOOL_DIR="${IPD_HOME}/tool"
IPD_BIN_DIR="${IPD_HOME}/bin"

SCRIPT_SOURCE="${BASH_SOURCE[0]:-}"
SCRIPT_DIR=""
if [[ -n "$SCRIPT_SOURCE" && -f "$SCRIPT_SOURCE" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_SOURCE")" && pwd)"
fi

LOCAL_INSTALL=false
INCLUDE_PRE=false
TARGET_VERSION=""
HARNESS_ARGS=()

usage() {
  cat <<'EOF'
Usage: install.sh [OPTIONS]

Install the standalone ipd CLI into ~/.ipd/bin (~/.ipd/tool venv), add it to PATH,
and materialize ~/.ipd/VERSION, ~/.ipd/skills/ipd, and ~/.ipd/harnesses.json.

Options:
  --local                 Build and install from the local repository checkout
  --version <tag>         Install a specific GitHub release tag (e.g. v2.0.0)
  --pre                   Include pre-release versions (e.g. v2.0-rc1)
  --harnesses <list>      Comma-separated subset (copilot,claude,antigravity)
  --keep-legacy           Do not remove legacy v1 skill directories
  --dry-run               Preview harness registration without mutating disk
  -h, --help              Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --local)
      LOCAL_INSTALL=true
      shift
      ;;
    --pre)
      INCLUDE_PRE=true
      shift
      ;;
    --version)
      if [[ $# -lt 2 ]]; then
        echo "Error: --version requires a tag argument" >&2
        exit 2
      fi
      TARGET_VERSION="$2"
      shift 2
      ;;
    --harnesses)
      if [[ $# -lt 2 ]]; then
        echo "Error: --harnesses requires a comma-separated list" >&2
        exit 2
      fi
      HARNESS_ARGS+=(--harnesses "$2")
      shift 2
      ;;
    --keep-legacy|--dry-run)
      HARNESS_ARGS+=("$1")
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: Unknown option '$1'" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if ! command -v uv >/dev/null 2>&1; then
  echo "Error: 'uv' is required to install ipd-framework v2. See https://docs.astral.sh/uv/" >&2
  exit 1
fi

TMP_DIR=""
cleanup() {
  if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup EXIT

# Remove any prior default-location uv tool install so it cannot shadow ~/.ipd/bin/ipd
uv tool uninstall ipd-framework >/dev/null 2>&1 || true

mkdir -p "$IPD_HOME" "$IPD_TOOL_DIR" "$IPD_BIN_DIR"
export UV_TOOL_DIR="$IPD_TOOL_DIR"
export UV_TOOL_BIN_DIR="$IPD_BIN_DIR"

if [[ "$LOCAL_INSTALL" == true ]]; then
  if [[ -z "$SCRIPT_DIR" || ! -f "$SCRIPT_DIR/pyproject.toml" ]]; then
    echo "Error: --local requires running install.sh from a local ipd-framework checkout." >&2
    exit 2
  fi
  TMP_DIR="$(mktemp -d)"
  uv build --wheel --out-dir "$TMP_DIR" "$SCRIPT_DIR"
  WHEEL_FILE="$(find "$TMP_DIR" -maxdepth 1 -name 'ipd_framework-*.whl' | head -n 1)"
  if [[ -z "$WHEEL_FILE" ]]; then
    echo "Error: Failed to locate built wheel in $TMP_DIR" >&2
    exit 1
  fi
  uv tool install --force "$WHEEL_FILE"
else
  if ! command -v curl >/dev/null 2>&1; then
    echo "Error: 'curl' is required for remote installation." >&2
    exit 1
  fi

  if [[ -n "$TARGET_VERSION" ]]; then
    TAG="${TARGET_VERSION#v}"
    API_URL="${RELEASES_API}/tags/v${TAG}"
  elif [[ "$INCLUDE_PRE" == true ]]; then
    API_URL="${RELEASES_API}?per_page=20"
  else
    API_URL="${RELEASES_API}/latest"
  fi

  RELEASE_JSON="$(curl -fsSL -H "Accept: application/vnd.github+json" -H "User-Agent: ipd-installer" "$API_URL")"

  PY_BIN=""
  if command -v python3 >/dev/null 2>&1; then
    PY_BIN="python3"
  elif command -v python >/dev/null 2>&1; then
    PY_BIN="python"
  fi

  resolve_install_spec() {
    local code='
import json, re, sys
data = json.load(sys.stdin)
if isinstance(data, list):
    candidates = [r for r in data if isinstance(r, dict) and not r.get("draft") and r.get("tag_name")]
    if not candidates:
        raise SystemExit("No releases found")
    def key(r):
        m = re.match(r"^[vV]?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[.-]?([A-Za-z0-9.-]+))?", r["tag_name"])
        if not m:
            return (0, 0, 0, 0, "")
        return (int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0), 0 if m.group(4) else 1, m.group(4) or "")
    rel = max(candidates, key=key)
else:
    rel = data
assets = [a for a in (rel.get("assets") or []) if isinstance(a, dict) and str(a.get("name", "")).endswith(".whl") and a.get("browser_download_url")]
if assets:
    print(assets[0]["browser_download_url"])
else:
    print("git+" + sys.argv[1] + "@" + rel["tag_name"])
'
    if [[ -n "$PY_BIN" ]]; then
      "$PY_BIN" -c "$code" "$REPO_GIT_URL"
    else
      uv run --no-project python -c "$code" "$REPO_GIT_URL"
    fi
  }

  INSTALL_SPEC="$(printf '%s' "$RELEASE_JSON" | resolve_install_spec)"
  uv tool install --force "$INSTALL_SPEC"
fi

if [[ -x "${IPD_BIN_DIR}/ipd" ]]; then
  IPD_BIN="${IPD_BIN_DIR}/ipd"
elif [[ -x "${IPD_BIN_DIR}/ipd.exe" ]]; then
  IPD_BIN="${IPD_BIN_DIR}/ipd.exe"
else
  echo "Error: 'ipd' was installed but could not be located in ${IPD_BIN_DIR}" >&2
  exit 1
fi

PATH_NEEDS_UPDATE=false
RESOLVED_IN_PATH="$(command -v ipd || true)"
if [[ -z "$RESOLVED_IN_PATH" || "$(dirname "$RESOLVED_IN_PATH")" != "$IPD_BIN_DIR" ]]; then
  uv tool update-shell >/dev/null 2>&1 || true
  PATH_NEEDS_UPDATE=true
fi

if [[ ${#HARNESS_ARGS[@]} -gt 0 ]]; then
  "$IPD_BIN" harnesses "${HARNESS_ARGS[@]}"
else
  "$IPD_BIN" harnesses
fi

echo ""
echo "Installed standalone ipd CLI: ${IPD_BIN}"
echo "Tool env:         ${IPD_TOOL_DIR}"
echo "Version ref:      ${IPD_HOME}/VERSION"
echo "Skill store:      ${IPD_HOME}/skills/ipd"
echo "Harness registry: ${IPD_HOME}/harnesses.json"

if [[ "$PATH_NEEDS_UPDATE" == true ]]; then
  UNAME_S="$(uname -s 2>/dev/null || echo "")"
  SHELL_NAME="$(basename "${SHELL:-bash}")"
  echo ""
  echo "PATH update required for this shell session:"
  case "$UNAME_S" in
    MINGW*|MSYS*|CYGWIN*)
      echo "  uv updated your Windows User PATH (restart Git Bash for new sessions)."
      echo "  For this session, run:"
      echo "    export PATH=\"${IPD_BIN_DIR}:\$PATH\""
      ;;
    *)
      if [[ "$SHELL_NAME" == "fish" ]]; then
        echo "  For this session / future fish sessions, run:"
        echo "    fish_add_path \"${IPD_BIN_DIR}\""
      else
        case "$SHELL_NAME" in
          zsh)  RC_FILE="~/.zshrc" ;;
          bash) RC_FILE="~/.bashrc" ;;
          *)    RC_FILE="~/.profile" ;;
        esac
        echo "  For this session, run:"
        echo "    export PATH=\"${IPD_BIN_DIR}:\$PATH\""
        echo "  (Persisted via 'uv tool update-shell'; reload ${RC_FILE} or restart your shell.)"
      fi
      ;;
  esac
fi

echo "Run 'ipd help' to inspect available commands."
