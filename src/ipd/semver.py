"""Semantic version parsing and comparison helpers (stdlib only)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_VERSION_RE = re.compile(
    r"^[vV]?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[.-]?([A-Za-z0-9.-]+))?$"
)
_PRE_PART_RE = re.compile(r"[A-Za-z]+|\d+")
_STAGE_RANKS = {
    "dev": 0,
    "a": 1,
    "alpha": 1,
    "b": 2,
    "beta": 2,
    "rc": 3,
    "c": 3,
    "pre": 3,
    "preview": 3,
}


@dataclass(frozen=True)
class ParsedVersion:
    """Normalized semantic version for ordering and comparison."""

    major: int
    minor: int
    patch: int
    prerelease: tuple[tuple[int, int, str], ...] | None = None

    @property
    def is_prerelease(self) -> bool:
        """Return True if this version has a pre-release qualifier."""
        return self.prerelease is not None

    @property
    def sort_key(
        self,
    ) -> tuple[int, int, int, int, tuple[tuple[int, int, str], ...]]:
        """Return a comparable tuple where final releases sort after pre-releases."""
        return (
            self.major,
            self.minor,
            self.patch,
            1 if self.prerelease is None else 0,
            self.prerelease or (),
        )


def _tokenize_prerelease(raw: str) -> tuple[tuple[int, int, str], ...]:
    tokens: list[tuple[int, int, str]] = []
    for segment in re.split(r"[.-]+", raw.strip()):
        if not segment:
            continue
        for part in _PRE_PART_RE.findall(segment):
            if part.isdigit():
                tokens.append((2, int(part), ""))
            else:
                lower = part.lower()
                if lower in _STAGE_RANKS:
                    tokens.append((0, _STAGE_RANKS[lower], ""))
                else:
                    tokens.append((1, 0, lower))
    return tuple(tokens)


def parse_version(raw: str) -> ParsedVersion:
    """Parse a version or tag string (e.g. 'v2.0-rc1', '2.0.0', 'v0.3.1') into ParsedVersion."""
    cleaned = raw.strip()
    if "+" in cleaned:
        cleaned = cleaned.split("+", 1)[0]
    match = _VERSION_RE.match(cleaned)
    if not match:
        raise ValueError(f"Invalid version string: {raw!r}")

    major = int(match.group(1))
    minor = int(match.group(2)) if match.group(2) is not None else 0
    patch = int(match.group(3)) if match.group(3) is not None else 0
    pre_raw = match.group(4)
    prerelease = _tokenize_prerelease(pre_raw) if pre_raw else None
    if prerelease == ():
        prerelease = None
    return ParsedVersion(major=major, minor=minor, patch=patch, prerelease=prerelease)


def normalize_version_str(raw: str) -> str:
    """Strip a leading 'v'/'V' prefix from a version tag (e.g. 'v2.0.0' -> '2.0.0')."""
    cleaned = raw.strip()
    if len(cleaned) >= 2 and cleaned[0] in ("v", "V") and cleaned[1].isdigit():
        return cleaned[1:]
    return cleaned


def is_newer_version(candidate: str, current: str) -> bool:
    """Return True if candidate represents a strictly newer version than current."""
    try:
        return parse_version(candidate).sort_key > parse_version(current).sort_key
    except ValueError:
        return False
