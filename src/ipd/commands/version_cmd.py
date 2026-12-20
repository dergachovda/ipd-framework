"""Implementation of 'ipd version'."""

from __future__ import annotations

from typing import Any

from ipd import SCHEMA_VERSION, __version__
from ipd.commands.update_cmd import _fetch_release_info


def run_version(*, check: bool = False) -> dict[str, Any]:
    """Return CLI version and schema_version, optionally checking GitHub Releases."""
    payload: dict[str, Any] = {
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
    }
    if check:
        release = _fetch_release_info(None)
        latest_tag = str(release["tag_name"])
        payload["latest_version"] = latest_tag
        payload["update_available"] = latest_tag.lstrip("v") != __version__.lstrip("v")
    return payload
