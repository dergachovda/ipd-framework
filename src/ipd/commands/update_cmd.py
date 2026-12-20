"""Implementation of 'ipd update'."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from ipd import __version__
from ipd.errors import EXIT_IO, EXIT_NETWORK, IpdError
from ipd.harnesses import default_bin_dir, default_tool_dir, load_harnesses_config, register_and_install_harnesses
from ipd.paths import to_posix
from ipd.semver import is_newer_version, normalize_version_str, parse_version

DEFAULT_RELEASES_BASE = "https://api.github.com/repos/dergachovda/ipd-framework/releases"
DEFAULT_REPO_GIT_URL = "https://github.com/dergachovda/ipd-framework.git"


def _select_release_from_list(releases: list[Any], url: str) -> dict[str, Any]:
    candidates = [
        item
        for item in releases
        if isinstance(item, dict) and not item.get("draft", False) and item.get("tag_name")
    ]
    if not candidates:
        raise IpdError("RELEASE_FETCH_FAILED", f"No non-draft releases found at {url}", EXIT_NETWORK)

    def _sort_key(entry: dict[str, Any]) -> tuple[int, tuple[int, int, int, int, tuple[tuple[int, int, str], ...]]]:
        tag = str(entry["tag_name"])
        try:
            return (1, parse_version(tag).sort_key)
        except ValueError:
            return (0, (0, 0, 0, 0, ()))

    return max(candidates, key=_sort_key)


def _fetch_release_info(version: str | None, *, include_prerelease: bool = False) -> dict[str, Any]:
    override = os.environ.get("IPD_RELEASES_API", "").strip()
    if override:
        url = override
    elif version:
        tag = version if version.startswith("v") else f"v{version}"
        url = f"{DEFAULT_RELEASES_BASE}/tags/{tag}"
    elif include_prerelease:
        url = f"{DEFAULT_RELEASES_BASE}?per_page=20"
    else:
        url = f"{DEFAULT_RELEASES_BASE}/latest"

    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"ipd-cli/{__version__}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise IpdError("RELEASE_FETCH_FAILED", f"Failed to query release metadata from {url}: {exc}", EXIT_NETWORK) from exc

    if isinstance(payload, list):
        return _select_release_from_list(payload, url)

    if not isinstance(payload, dict) or not payload.get("tag_name"):
        raise IpdError("RELEASE_FETCH_FAILED", f"Invalid release payload from {url}", EXIT_NETWORK)
    return payload


def _resolve_install_target(release: dict[str, Any]) -> str:
    """Prefer an attached .whl release asset; fall back to git+<repo>@<tag>."""
    assets = release.get("assets")
    if isinstance(assets, list):
        wheels = [
            asset
            for asset in assets
            if isinstance(asset, dict)
            and str(asset.get("name", "")).endswith(".whl")
            and asset.get("browser_download_url")
        ]
        if wheels:
            preferred = [w for w in wheels if str(w.get("name", "")).startswith("ipd_framework")]
            chosen = preferred[0] if preferred else wheels[0]
            return str(chosen["browser_download_url"])

    tag = str(release["tag_name"])
    return f"git+{DEFAULT_REPO_GIT_URL}@{tag}"


def _upgrade_cli_package(install_target: str) -> None:
    """Upgrade the standalone ipd CLI via 'uv tool install --force' inside ~/.ipd."""
    uv_bin = shutil.which("uv")
    if not uv_bin:
        raise IpdError("UV_NOT_FOUND", "Could not find 'uv' on PATH to upgrade ipd", EXIT_IO)

    tool_dir = default_tool_dir()
    bin_dir = default_bin_dir()
    env = {
        **os.environ,
        "UV_TOOL_DIR": str(tool_dir),
        "UV_TOOL_BIN_DIR": str(bin_dir),
    }

    proc = subprocess.run(
        [uv_bin, "tool", "install", "--force", install_target],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        lower = detail.lower()
        if os.name == "nt" or any(
            marker in lower for marker in ("access is denied", "os error 5", "being used by another process")
        ):
            if os.name == "nt" and not os.environ.get("MSYSTEM"):
                manual_cmd = (
                    f'$env:UV_TOOL_DIR="{tool_dir}"; $env:UV_TOOL_BIN_DIR="{bin_dir}"; '
                    f'uv tool install --force {install_target}; ipd harnesses --refresh-only'
                )
            else:
                manual_cmd = (
                    f'UV_TOOL_DIR="{to_posix(tool_dir)}" UV_TOOL_BIN_DIR="{to_posix(bin_dir)}" '
                    f'uv tool install --force {install_target} && ipd harnesses --refresh-only'
                )
            raise IpdError(
                "CLI_UPGRADE_LOCKED",
                f"Cannot replace running ipd executable. Run manually: {manual_cmd}",
                EXIT_IO,
            )
        raise IpdError("CLI_UPGRADE_FAILED", f"Failed to upgrade ipd via uv: {detail}", EXIT_NETWORK)


def _refresh_installed_harnesses(*, upgraded: bool) -> list[dict[str, str]]:
    """Refresh registered harnesses, invoking the newly upgraded ipd binary when possible."""
    if upgraded:
        bin_name = "ipd.exe" if os.name == "nt" else "ipd"
        candidate = default_bin_dir() / bin_name
        ipd_bin = str(candidate) if candidate.exists() else shutil.which("ipd")
        if ipd_bin:
            proc = subprocess.run(
                [ipd_bin, "harnesses", "--refresh-only", "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if proc.returncode == 0 and proc.stdout.strip():
                try:
                    envelope = json.loads(proc.stdout)
                except json.JSONDecodeError:
                    envelope = None
                if isinstance(envelope, dict) and envelope.get("ok") and isinstance(envelope.get("data"), dict):
                    installed = envelope["data"].get("installed")
                    if isinstance(installed, list):
                        return installed

    return register_and_install_harnesses(source=None, refresh_only=True)["installed"]


def run_update(
    repo: Path,
    *,
    check: bool = False,
    pre: bool = False,
    version: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Check GitHub Releases, upgrade the standalone ipd CLI if needed, and refresh harnesses."""
    _ = repo
    release = _fetch_release_info(version, include_prerelease=pre)
    latest_tag = str(release["tag_name"])
    latest_version = normalize_version_str(latest_tag)
    prerelease = bool(release.get("prerelease", False))
    update_available = is_newer_version(latest_tag, __version__)
    install_target = _resolve_install_target(release)
    harnesses_path, harnesses = load_harnesses_config()

    if check or dry_run:
        return {
            "dry_run": dry_run,
            "check": check,
            "pre": pre,
            "current_version": __version__,
            "latest_version": latest_version,
            "prerelease": prerelease,
            "update_available": update_available,
            "install_target": install_target,
            "harnesses_config": to_posix(harnesses_path),
            "harnesses_count": len(harnesses),
        }

    should_upgrade = update_available or (version is not None) or force
    if should_upgrade:
        _upgrade_cli_package(install_target)

    refreshed = _refresh_installed_harnesses(upgraded=should_upgrade)

    return {
        "dry_run": False,
        "check": False,
        "pre": pre,
        "current_version": __version__,
        "latest_version": latest_version,
        "prerelease": prerelease,
        "update_available": update_available,
        "upgraded": should_upgrade,
        "install_target": install_target,
        "refreshed_harnesses": refreshed,
    }
