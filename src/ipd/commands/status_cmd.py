"""Implementation of 'ipd status'."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_IO, IpdError
from ipd.lock import inspect_lock

_NEXTID_RE = re.compile(r"^[0-9]{4}$")


def run_status(repo: Path) -> dict[str, Any]:
    """Return current IPD tracker status, open/in-progress items, and stale locks."""
    cfg = load_config(repo)
    ipd_dir = repo / ".ipd"

    nextid_path = ipd_dir / "nextid"
    if not nextid_path.exists():
        raise IpdError("INVALID_NEXTID", "Missing .ipd/nextid", EXIT_IO)
    next_id = nextid_path.read_text(encoding="utf-8").strip()
    if not _NEXTID_RE.match(next_id) or next_id == "0000":
        raise IpdError("INVALID_NEXTID", f"Invalid .ipd/nextid value: {next_id!r}", EXIT_IO)

    in_progress: list[dict[str, Any]] = []
    open_items: list[dict[str, Any]] = []

    index_path = ipd_dir / "index.json"
    if index_path.exists():
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise IpdError("INVALID_INDEX", f"Failed to parse .ipd/index.json: {exc}", EXIT_IO) from exc
        if not isinstance(index_data, dict):
            raise IpdError("INVALID_INDEX", ".ipd/index.json must be a JSON object", EXIT_IO)

        raw_items = index_data.get("items", [])
        if not isinstance(raw_items, list):
            raise IpdError("INVALID_INDEX", ".ipd/index.json 'items' must be a list", EXIT_IO)

        by_id = {
            item["id"]: item
            for item in raw_items
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        }
        terminal = {"implemented", "dropped", "rejected", "wont_fix"}

        for item in raw_items:
            if not isinstance(item, dict):
                continue
            status = item.get("status")
            if status in terminal:
                continue
            entry: dict[str, Any] = {
                "id": item.get("id"),
                "status": status,
                "title": item.get("title"),
            }
            if item.get("parent"):
                entry["parent"] = item["parent"]
            children = item.get("children")
            if isinstance(children, list) and children:
                done_count = sum(
                    1
                    for cid in children
                    if by_id.get(cid, {}).get("status") in terminal
                )
                entry["children_total"] = len(children)
                entry["children_terminal"] = done_count
            open_items.append(entry)
            if status == "in_progress":
                in_progress.append(entry)

    stale_locks: list[dict[str, Any]] = []
    lock_info = inspect_lock(ipd_dir / "nextid.lock")
    if lock_info is not None and lock_info["stale"]:
        lock_info["path"] = ".ipd/nextid.lock"
        stale_locks.append(lock_info)

    return {
        "next_id": next_id,
        "storage_mode": cfg.storage_mode,
        "layout": cfg.layout,
        "adr_dir": cfg.adr_dir,
        "in_progress": in_progress,
        "open_items": open_items,
        "stale_locks": stale_locks,
    }
