"""Implementation of 'ipd search'."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_IO, IpdError
from ipd.paths import normalize_id
from ipd.store import scan_repository


def _matches_query(entry: dict[str, Any], query_lower: str) -> bool:
    haystack_parts = [
        str(entry.get("id", "")),
        str(entry.get("slug", "")),
        str(entry.get("title", "")),
        *[str(t) for t in entry.get("tags", [])],
        *[str(s) for s in entry.get("symptoms", [])],
        *[str(v) for v in entry.get("verification", [])],
    ]
    return any(query_lower in part.lower() for part in haystack_parts)


def run_search(
    repo: Path,
    *,
    query: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    symptom: str | None = None,
    parent: str | None = None,
) -> dict[str, Any]:
    """Search indexed work items and ADRs."""
    cfg = load_config(repo)
    clean_parent = normalize_id(parent) if parent else None
    query_lower = query.strip().lower() if query and query.strip() else None
    status_filter = status.strip() if status and status.strip() else None
    tag_filter = tag.strip().lower() if tag and tag.strip() else None
    symptom_filter = symptom.strip().lower() if symptom and symptom.strip() else None

    index_path = repo / ".ipd" / "index.json"
    if index_path.exists():
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise IpdError("INVALID_INDEX", f"Failed to parse .ipd/index.json: {exc}", EXIT_IO) from exc
        raw_items = index_data.get("items", [])
        raw_adrs = index_data.get("adrs", [])
    else:
        raw_items, raw_adrs = scan_repository(repo, cfg)

    matched_items: list[dict[str, Any]] = []
    if symptom_filter is None:
        for item in raw_items:
            if status_filter and item.get("status") != status_filter:
                continue
            if clean_parent and item.get("parent") != clean_parent:
                continue
            if tag_filter and not any(str(t).lower() == tag_filter for t in item.get("tags", [])):
                continue
            if query_lower and not _matches_query(item, query_lower):
                continue
            matched_items.append(item)

    matched_adrs: list[dict[str, Any]] = []
    if clean_parent is None:
        for adr in raw_adrs:
            if status_filter and adr.get("status") != status_filter:
                continue
            if tag_filter and not any(str(t).lower() == tag_filter for t in adr.get("tags", [])):
                continue
            if symptom_filter and not any(symptom_filter in str(s).lower() for s in adr.get("symptoms", [])):
                continue
            if query_lower and not _matches_query(adr, query_lower):
                continue
            matched_adrs.append(adr)

    return {
        "items": matched_items,
        "adrs": matched_adrs,
        "total": len(matched_items) + len(matched_adrs),
    }
