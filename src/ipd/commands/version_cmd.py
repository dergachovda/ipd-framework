"""Implementation of 'ipd version'."""

from __future__ import annotations

from typing import Any

from ipd import SCHEMA_VERSION, __version__
from ipd.commands.update_cmd import _fetch_release_info
from ipd.semver import is_newer_version, normalize_version_str


def run_version(*, check: bool = False, pre: bool = False) -> dict[str, Any]:
    """Return CLI version and schema_version, optionally checking GitHub Releases."""
    payload: dict[str, Any] = {
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
    }
    if check:
        release = _fetch_release_info(None, include_prerelease=pre)
        latest_tag = str(release["tag_name"])
        payload["latest_version"] = normalize_version_str(latest_tag)
        payload["prerelease"] = bool(release.get("prerelease", False))
        payload["update_available"] = is_newer_version(latest_tag, __version__)
    return payload
