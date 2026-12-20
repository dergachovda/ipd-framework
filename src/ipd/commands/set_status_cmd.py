"""Implementation of 'ipd set-status'."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_CONFLICT, IpdError
from ipd.frontmatter import dump_frontmatter, parse_frontmatter
from ipd.paths import normalize_id, to_posix, utc_now_iso
from ipd.store import MUTABLE_SET_STATUSES, find_item_files, rebuild_index


def run_set_status(
    repo: Path,
    *,
    item_id: str,
    status: str,
    reason: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Transition work-item status (rejecting 'implemented' directly)."""
    cfg = load_config(repo)
    clean_id = normalize_id(item_id)
    clean_status = status.strip()

    if clean_status == "implemented":
        raise IpdError(
            "USE_CLOSE",
            f"Cannot set {clean_id} to 'implemented' directly; use 'ipd close {clean_id}'",
            EXIT_CONFLICT,
        )
    if clean_status not in MUTABLE_SET_STATUSES:
        raise IpdError(
            "INVALID_STATUS",
            f"Invalid status {clean_status!r}; expected one of {MUTABLE_SET_STATUSES}",
            EXIT_CONFLICT,
        )

    idea_path, plan_path = find_item_files(repo, clean_id, cfg)
    if idea_path is None and plan_path is None:
        raise IpdError("NOT_FOUND", f"Work item {clean_id} not found", EXIT_CONFLICT)

    updated_files: list[str] = []
    now = utc_now_iso()

    for path in (idea_path, plan_path):
        if path is None:
            continue
        updated_files.append(to_posix(path, repo))
        if not dry_run:
            meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
            meta["status"] = clean_status
            meta["updated"] = now
            if reason is not None and reason.strip():
                meta["reason"] = reason.strip()
            path.write_text(dump_frontmatter(meta, body), encoding="utf-8")

    if not dry_run:
        rebuild_index(repo, cfg, dry_run=False)

    return {
        "dry_run": dry_run,
        "id": clean_id,
        "status": clean_status,
        "reason": reason.strip() if reason and reason.strip() else None,
        "updated_files": updated_files,
    }
