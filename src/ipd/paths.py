"""Path, timestamp, ID, and slug helpers."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from ipd.errors import EXIT_CONFLICT, IpdError

_ID_RE = re.compile(r"^[0-9]{4}$")
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def to_posix(path: Path, base: Path | None = None) -> str:
    """Return a POSIX-normalized string path, optionally relative to base."""
    target = path
    if base is not None:
        try:
            target = path.resolve().relative_to(base.resolve())
        except ValueError:
            target = path
    return target.as_posix()


def utc_now_iso() -> str:
    """Return current UTC time formatted as ISO-8601 (YYYY-MM-DDTHH:MM:SSZ)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_id(raw: str) -> str:
    """Validate and return a 4-digit non-zero NNNN work-item ID."""
    val = raw.strip()
    if not _ID_RE.match(val) or val == "0000":
        raise IpdError("INVALID_ID", f"Invalid IPD ID '{raw}'; expected 0001-9999", EXIT_CONFLICT)
    return val


def validate_slug(slug: str) -> str:
    """Validate kebab-case slug."""
    val = slug.strip()
    if not _SLUG_RE.match(val):
        raise IpdError(
            "INVALID_SLUG",
            f"Invalid slug '{slug}'; expected lowercase alphanumeric kebab-case",
            EXIT_CONFLICT,
        )
    return val
