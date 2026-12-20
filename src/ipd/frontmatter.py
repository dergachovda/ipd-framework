"""Deterministic zero-dependency YAML frontmatter parser and serializer."""

from __future__ import annotations

import json
from typing import Iterable

from ipd.errors import EXIT_IO, IpdError

CANONICAL_KEY_ORDER = (
    "id",
    "kind",
    "status",
    "title",
    "created",
    "updated",
    "parent",
    "children",
    "tags",
    "symptoms",
    "verification",
    "spec_impact",
    "supersedes",
    "superseded_by",
    "reason",
)


def _unquote(raw: str) -> str:
    val = raw.strip()
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        try:
            decoded = json.loads(val)
            if isinstance(decoded, str):
                return decoded
        except json.JSONDecodeError:
            pass
        return val[1:-1]
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")
    return val


def _parse_inline_list(raw: str) -> list[str]:
    inner = raw[1:-1].strip()
    if not inner:
        return []
    items: list[str] = []
    cur: list[str] = []
    quote: str | None = None
    escape = False
    for ch in inner:
        if escape:
            cur.append(ch)
            escape = False
            continue
        if quote == '"' and ch == "\\":
            cur.append(ch)
            escape = True
            continue
        if ch in ('"', "'"):
            if quote is None:
                quote = ch
            elif quote == ch:
                quote = None
            cur.append(ch)
            continue
        if ch == "," and quote is None:
            token = "".join(cur).strip()
            if token:
                items.append(_unquote(token))
            cur = []
            continue
        cur.append(ch)
    if quote is not None:
        raise IpdError("INVALID_FRONTMATTER", f"Unterminated string in inline list: {raw}", EXIT_IO)
    tail = "".join(cur).strip()
    if tail:
        items.append(_unquote(tail))
    return items


def parse_frontmatter(text: str) -> tuple[dict[str, str | list[str]], str]:
    """Parse leading YAML frontmatter and return (metadata, body)."""
    normalized = text.replace("\r\n", "\n")
    lines = normalized.split("\n")
    if not lines or lines[0].strip() != "---":
        raise IpdError("INVALID_FRONTMATTER", "Missing opening '---' frontmatter delimiter", EXIT_IO)

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise IpdError("INVALID_FRONTMATTER", "Missing closing '---' frontmatter delimiter", EXIT_IO)

    meta: dict[str, str | list[str]] = {}
    fm_lines = lines[1:end_idx]
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if line[0].isspace():
            raise IpdError("INVALID_FRONTMATTER", f"Unexpected indented line in frontmatter: {line}", EXIT_IO)
        if ":" not in line:
            raise IpdError("INVALID_FRONTMATTER", f"Expected 'key: value' in frontmatter: {line}", EXIT_IO)

        key, rest = line.split(":", 1)
        key = key.strip()
        if not key:
            raise IpdError("INVALID_FRONTMATTER", f"Empty key in frontmatter: {line}", EXIT_IO)
        val = rest.strip()

        if val == "":
            # Block list (e.g. "- item") or empty string
            items: list[str] = []
            j = i + 1
            while j < len(fm_lines):
                sub = fm_lines[j]
                sub_stripped = sub.strip()
                if not sub_stripped:
                    j += 1
                    continue
                if sub[0].isspace() and sub_stripped.startswith("- "):
                    items.append(_unquote(sub_stripped[2:]))
                    j += 1
                    continue
                if sub[0].isspace() and sub_stripped == "-":
                    items.append("")
                    j += 1
                    continue
                break
            if items:
                meta[key] = items
                i = j
                continue
            meta[key] = ""
            i += 1
            continue

        if val.startswith("[") and val.endswith("]"):
            meta[key] = _parse_inline_list(val)
        else:
            meta[key] = _unquote(val)
        i += 1

    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def _ordered_keys(keys: Iterable[str]) -> list[str]:
    key_set = set(keys)
    ordered = [k for k in CANONICAL_KEY_ORDER if k in key_set]
    remaining = sorted(k for k in key_set if k not in CANONICAL_KEY_ORDER)
    return ordered + remaining


def dump_frontmatter(meta: dict[str, str | list[str]], body: str) -> str:
    """Serialize metadata and body into deterministic YAML frontmatter + markdown."""
    out_lines = ["---"]
    for key in _ordered_keys(meta.keys()):
        val = meta[key]
        if isinstance(val, list):
            encoded = ", ".join(json.dumps(str(item), ensure_ascii=False) for item in val)
            out_lines.append(f"{key}: [{encoded}]")
        else:
            out_lines.append(f"{key}: {json.dumps(str(val), ensure_ascii=False)}")
    out_lines.append("---")
    clean_body = body.replace("\r\n", "\n")
    if clean_body:
        return "\n".join(out_lines) + "\n" + clean_body
    return "\n".join(out_lines) + "\n"
