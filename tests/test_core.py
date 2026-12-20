"""Unit tests for core ipd modules (frontmatter, lock, paths)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from ipd.errors import EXIT_CONFLICT, EXIT_IO, IpdError
from ipd.frontmatter import dump_frontmatter, parse_frontmatter
from ipd.lock import acquire_lock, inspect_lock
from ipd.paths import normalize_id, to_posix, validate_slug


def test_frontmatter_roundtrip_and_crlf() -> None:
    meta = {
        "id": "0012",
        "kind": "idea",
        "status": "idea",
        "title": "v2: architecture & contract",
        "created": "2026-12-20T10:00:00Z",
        "updated": "2026-12-20T10:00:00Z",
        "tags": ["cli", "v2"],
    }
    body = "# IDEA-0012\n\nBody text.\n"
    serialized = dump_frontmatter(meta, body)
    parsed_meta, parsed_body = parse_frontmatter(serialized.replace("\n", "\r\n"))
    assert parsed_meta == meta
    assert parsed_meta["id"] == "0012"
    assert parsed_body == body


def test_frontmatter_block_list_and_malformed() -> None:
    text = "---\nid: '0005'\ntags:\n  - alpha\n  - beta\n---\nHello\n"
    meta, body = parse_frontmatter(text)
    assert meta["id"] == "0005"
    assert meta["tags"] == ["alpha", "beta"]
    assert body == "Hello\n"

    with pytest.raises(IpdError) as exc_info:
        parse_frontmatter("no frontmatter here")
    assert exc_info.value.exit_code == EXIT_IO


def test_lock_acquire_release_and_timeout(tmp_path: Path) -> None:
    lock_path = tmp_path / ".ipd" / "nextid.lock"
    with acquire_lock(lock_path):
        assert lock_path.exists()
        info = inspect_lock(lock_path)
        assert info is not None
        assert info["pid"] == os.getpid()
        assert info["stale"] is False

        with pytest.raises(IpdError) as exc_info:
            with acquire_lock(lock_path, timeout_s=0.1, poll_s=0.02):
                pass
        assert exc_info.value.code == "LOCK_TIMEOUT"
        assert exc_info.value.exit_code == EXIT_IO

    assert not lock_path.exists()


def test_lock_reclaims_stale_ttl(tmp_path: Path) -> None:
    lock_path = tmp_path / ".ipd" / "nextid.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(
        json.dumps({"pid": 999999, "created": "2020-01-01T00:00:00Z"}) + "\n",
        encoding="utf-8",
    )
    info = inspect_lock(lock_path)
    assert info is not None and info["stale"] is True

    with acquire_lock(lock_path):
        assert lock_path.exists()
    assert not lock_path.exists()


def test_paths_and_ids() -> None:
    assert normalize_id("0012") == "0012"
    with pytest.raises(IpdError) as exc_info:
        normalize_id("0000")
    assert exc_info.value.exit_code == EXIT_CONFLICT

    assert validate_slug("v2-cli-contract") == "v2-cli-contract"
    with pytest.raises(IpdError):
        validate_slug("Bad_Slug")

    assert to_posix(Path("a/b/c.md")) == "a/b/c.md"
