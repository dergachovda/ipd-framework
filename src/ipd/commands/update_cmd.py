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
from ipd.errors import EXIT_CONFLICT, EXIT_IO, EXIT_NETWORK, IpdError
from ipd.paths import to_posix

DEFAULT_RELEASES_BASE = "https://api.github.com/repos/dergachovda/ipd-framework/releases"


def _fetch_release_info(version: str | None) -> dict[str, Any]:
    override = os.environ.get("IPD_RELEASES_API", "").strip()
    if override:
        url = override
    elif version:
        tag = version if version.startswith("v") else f"v{version}"
        url = f"{DEFAULT_RELEASES_BASE}/tags/{tag}"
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

    if not isinstance(payload, dict) or not payload.get("tag_name"):
        raise IpdError("RELEASE_FETCH_FAILED", f"Invalid release payload from {url}", EXIT_NETWORK)
    return payload


def _refresh_harness_link(source: Path, target: Path) -> str:
    """Atomically symlink target -> source, falling back to copy on Windows/WSL."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_link = target.parent / f".{target.name}.tmp-{os.getpid()}"
    try:
        if tmp_link.exists() or tmp_link.is_symlink():
            if tmp_link.is_dir() and not tmp_link.is_symlink():
                shutil.rmtree(tmp_link)
            else:
                tmp_link.unlink()
        os.symlink(source, tmp_link, target_is_directory=source.is_dir())
        if target.exists() and target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        os.replace(tmp_link, target)
        return "symlink"
    except OSError:
        if tmp_link.exists() or tmp_link.is_symlink():
            tmp_link.unlink(missing_ok=True)
        if target.is_symlink() or target.is_file():
            target.unlink(missing_ok=True)
        elif target.is_dir():
            shutil.rmtree(target)
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
        return "copy"


def _load_harnesses_config() -> tuple[Path, list[dict[str, Any]]]:
    override = os.environ.get("IPD_HARNESSES_CONFIG", "").strip()
    cfg_path = Path(override) if override else (Path.home() / ".config" / "ipd" / "harnesses.json")
    if not cfg_path.exists():
        return cfg_path, []
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IpdError("INVALID_CONFIG", f"Failed to parse {to_posix(cfg_path)}: {exc}", EXIT_IO) from exc

    entries = raw.get("harnesses", []) if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        raise IpdError("INVALID_CONFIG", f"Invalid harnesses format in {to_posix(cfg_path)}", EXIT_IO)
    return cfg_path, [e for e in entries if isinstance(e, dict)]


def run_update(
    repo: Path,
    *,
    check: bool = False,
    version: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Check GitHub Releases, verify clean git status if local clone, and refresh harness links."""
    release = _fetch_release_info(version)
    latest_tag = str(release["tag_name"])
    harnesses_path, harnesses = _load_harnesses_config()

    if check or dry_run:
        return {
            "dry_run": dry_run,
            "check": check,
            "current_version": __version__,
            "latest_version": latest_tag,
            "update_available": latest_tag.lstrip("v") != __version__.lstrip("v"),
            "harnesses_config": to_posix(harnesses_path),
            "harnesses_count": len(harnesses),
        }

    if (repo / ".git").exists() and not force:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=repo,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raise IpdError(
                "DIRTY_WORKTREE",
                "Local repository has uncommitted changes; commit/stash or pass --force",
                EXIT_CONFLICT,
            )

    refreshed: list[dict[str, str]] = []
    for entry in harnesses:
        name = str(entry.get("name", "unknown"))
        src_raw = entry.get("source")
        dst_raw = entry.get("target")
        if not src_raw or not dst_raw:
            continue
        src = Path(str(src_raw)).expanduser()
        dst = Path(str(dst_raw)).expanduser()
        if not src.exists():
            raise IpdError("FS_ERROR", f"Harness source missing for {name}: {to_posix(src)}", EXIT_IO)
        method = _refresh_harness_link(src, dst)
        refreshed.append({"name": name, "target": to_posix(dst), "method": method})

    return {
        "dry_run": False,
        "check": False,
        "current_version": __version__,
        "latest_version": latest_tag,
        "update_available": latest_tag.lstrip("v") != __version__.lstrip("v"),
        "refreshed_harnesses": refreshed,
    }
