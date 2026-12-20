"""Implementation of 'ipd migrate'."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ipd.config import (
    DEFAULT_LAYOUT,
    LEGACY_DIR_MOVES,
    LEGACY_MIGRATION_SOURCES,
    STAGED_SUBDIRS,
    IpdConfig,
    load_config,
    save_config,
)
from ipd.errors import EXIT_CONFLICT, IpdError
from ipd.lock import acquire_lock
from ipd.paths import to_posix
from ipd.store import rebuild_index


def _collect_planned_moves(repo: Path) -> tuple[list[dict[str, str]], list[str]]:
    """Collect legacy -> staged file/dir moves and detect destination collisions."""
    planned: list[dict[str, str]] = []
    conflicts: list[str] = []
    seen_dsts: set[str] = set()

    for old_rel, new_rel in LEGACY_DIR_MOVES:
        src_dir = repo / old_rel
        dst_dir = repo / new_rel
        if not src_dir.is_dir():
            continue
        for entry in sorted(src_dir.iterdir(), key=lambda p: p.name):
            dst_entry = dst_dir / entry.name
            dst_posix = to_posix(dst_entry, repo)
            if dst_entry.exists() or dst_posix in seen_dsts:
                conflicts.append(dst_posix)
            else:
                seen_dsts.add(dst_posix)
                planned.append({"from": to_posix(entry, repo), "to": dst_posix})

    return planned, conflicts


def run_migrate(repo: Path, *, dry_run: bool = False) -> dict[str, Any]:
    """Upgrade a legacy .ipd/ layout (raw/raws/ideas/plans/docs) to stage-ordered subfolders."""
    cfg = load_config(repo)

    planned_moves, conflicts = _collect_planned_moves(repo)
    if conflicts:
        raise IpdError(
            "MIGRATE_CONFLICT",
            f"Destination path(s) already exist: {', '.join(conflicts)}",
            EXIT_CONFLICT,
        )

    missing_dirs = [rel for rel in STAGED_SUBDIRS if not (repo / rel).is_dir()]
    decisions_index_rel = ".ipd/30_decisions/index.md"
    decisions_missing = not (repo / decisions_index_rel).is_file()
    to_create = list(missing_dirs)
    if decisions_missing:
        to_create.append(decisions_index_rel)

    to_remove = [rel for rel in LEGACY_MIGRATION_SOURCES if (repo / rel).is_dir()]

    if cfg.is_staged and not planned_moves and not to_remove and not to_create:
        if dry_run:
            return {
                "dry_run": True,
                "already_migrated": True,
                "from_layout": DEFAULT_LAYOUT,
                "to_layout": DEFAULT_LAYOUT,
                "would_create": [],
                "would_move": [],
                "would_remove_dirs": [],
                "decisions_index_path": decisions_index_rel,
            }
        return {
            "dry_run": False,
            "already_migrated": True,
            "from_layout": DEFAULT_LAYOUT,
            "to_layout": DEFAULT_LAYOUT,
            "created": [],
            "moved": [],
            "removed_dirs": [],
            "decisions_index_path": decisions_index_rel,
        }

    if dry_run:
        return {
            "dry_run": True,
            "already_migrated": False,
            "from_layout": cfg.layout,
            "to_layout": DEFAULT_LAYOUT,
            "would_create": to_create,
            "would_move": planned_moves,
            "would_remove_dirs": to_remove,
            "decisions_index_path": decisions_index_rel,
        }

    lock_path = repo / ".ipd" / "nextid.lock"
    with acquire_lock(lock_path):
        planned_moves, conflicts = _collect_planned_moves(repo)
        if conflicts:
            raise IpdError(
                "MIGRATE_CONFLICT",
                f"Destination path(s) already exist: {', '.join(conflicts)}",
                EXIT_CONFLICT,
            )

        for rel in STAGED_SUBDIRS:
            (repo / rel).mkdir(parents=True, exist_ok=True)

        for move in planned_moves:
            shutil.move(str(repo / move["from"]), str(repo / move["to"]))

        removed_dirs: list[str] = []
        for rel in LEGACY_MIGRATION_SOURCES:
            old_dir = repo / rel
            if old_dir.is_dir() and not any(old_dir.iterdir()):
                old_dir.rmdir()
                removed_dirs.append(rel)

        new_cfg = IpdConfig(
            schema_version=cfg.schema_version,
            adr_dir=cfg.adr_dir,
            storage_mode=cfg.storage_mode,
            layout=DEFAULT_LAYOUT,
        )
        if not cfg.is_staged:
            save_config(repo, new_cfg)

    sync_res = rebuild_index(repo, new_cfg, dry_run=False)
    return {
        "dry_run": False,
        "already_migrated": False,
        "from_layout": cfg.layout,
        "to_layout": DEFAULT_LAYOUT,
        "created": to_create,
        "moved": planned_moves,
        "removed_dirs": removed_dirs,
        "decisions_index_path": sync_res["decisions_index_path"],
    }
