"""Implementation of 'ipd search'."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_IO, IpdError
from ipd.paths import normalize_id, to_posix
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


def _extract_freeform_title(text: str, path: Path) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            heading = stripped[2:].strip()
            if heading:
                return heading
    return path.stem


def _scan_freeform_dir(
    repo: Path,
    directory: Path | None,
    stage: str,
    query_lower: str | None,
) -> list[dict[str, Any]]:
    if directory is None or not directory.is_dir():
        return []
    candidates = [
        p
        for p in directory.rglob("*")
        if p.is_file() and p.suffix.lower() in (".md", ".txt")
    ]
    candidates.sort(key=lambda p: to_posix(p, repo))
    results: list[dict[str, Any]] = []
    for path in candidates:
        rel_path = to_posix(path, repo)
        text = path.read_text(encoding="utf-8", errors="replace")
        title = _extract_freeform_title(text, path)
        if query_lower is not None:
            haystack = (rel_path, path.name, title, text)
            if not any(query_lower in part.lower() for part in haystack):
                continue
        results.append({"stage": stage, "file": rel_path, "title": title})
    return results


def run_search(
    repo: Path,
    *,
    query: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    symptom: str | None = None,
    parent: str | None = None,
    include_raws: bool = False,
    include_docs: bool = False,
    include_all: bool = False,
) -> dict[str, Any]:
    """Search indexed work items and ADRs, and optionally 00_raws/ and 40_docs/."""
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

    result: dict[str, Any] = {
        "items": matched_items,
        "adrs": matched_adrs,
        "total": len(matched_items) + len(matched_adrs),
    }

    has_structured_filter = any([status_filter, tag_filter, symptom_filter, clean_parent])
    want_raws = include_raws or include_all
    want_docs = include_docs or include_all

    if want_raws:
        raws = [] if has_structured_filter else _scan_freeform_dir(repo, cfg.raws_dir(repo), "raws", query_lower)
        result["raws"] = raws
        result["total"] += len(raws)
    if want_docs:
        docs = [] if has_structured_filter else _scan_freeform_dir(repo, cfg.docs_dir(repo), "docs", query_lower)
        result["docs"] = docs
        result["total"] += len(docs)

    return result
