"""Unit tests for semantic version parsing and comparison."""

from __future__ import annotations

import pytest

from ipd.semver import is_newer_version, normalize_version_str, parse_version


def test_parse_version_handles_tags_and_prereleases() -> None:
    v_final = parse_version("2.0.0")
    assert (v_final.major, v_final.minor, v_final.patch) == (2, 0, 0)
    assert v_final.is_prerelease is False

    v_rc = parse_version("v2.0-rc1")
    assert (v_rc.major, v_rc.minor, v_rc.patch) == (2, 0, 0)
    assert v_rc.is_prerelease is True

    v_build = parse_version("v1.2.3+build.42")
    assert (v_build.major, v_build.minor, v_build.patch) == (1, 2, 3)
    assert v_build.is_prerelease is False


def test_is_newer_version_ordering() -> None:
    assert is_newer_version("v0.3.1", "2.0.0") is False
    assert is_newer_version("v2.0-rc1", "2.0.0") is False
    assert is_newer_version("2.0.0", "2.0.0") is False
    assert is_newer_version("v2.0.0", "v2.0-rc1") is True
    assert is_newer_version("v2.0-rc2", "v2.0-rc1") is True
    assert is_newer_version("v2.0-rc10", "v2.0-rc2") is True
    assert is_newer_version("2.1.0", "2.0.0") is True

    # Prerelease stage ordering: dev < alpha < beta < rc < final
    ordered = [
        "2.0.0.dev0",
        "2.0.0-alpha.1",
        "2.0.0-beta.1",
        "2.0-rc1",
        "2.0.0",
    ]
    for earlier, later in zip(ordered, ordered[1:]):
        assert is_newer_version(later, earlier) is True
        assert is_newer_version(earlier, later) is False


def test_invalid_versions() -> None:
    with pytest.raises(ValueError):
        parse_version("not-a-version")
    assert is_newer_version("not-a-version", "2.0.0") is False
    assert is_newer_version("2.1.0", "bad") is False


def test_normalize_version_str() -> None:
    assert normalize_version_str("v2.0.0") == "2.0.0"
    assert normalize_version_str("V2.1.0-rc1") == "2.1.0-rc1"
    assert normalize_version_str("2.0.0") == "2.0.0"
