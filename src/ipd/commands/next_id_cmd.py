"""Implementation of 'ipd next-id'."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_CONFLICT, IpdError
from ipd.frontmatter import dump_frontmatter
from ipd.lock import acquire_lock
from ipd.paths import to_posix, utc_now_iso, validate_slug
from ipd.store import find_item_files, increment_id, read_next_id, rebuild_index, write_next_id


def build_idea_content(
    *,
    item_id: str,
    title: str,
    now: str,
    tags: list[str],
    parent: str | None = None,
    status: str = "idea",
) -> str:
    """Build YAML frontmatter + markdown body for a new idea stub."""
    meta: dict[str, str | list[str]] = {
        "id": item_id,
        "kind": "idea",
        "status": status,
        "title": title,
        "created": now,
        "updated": now,
        "tags": tags,
    }
    if parent:
        meta["parent"] = parent

    body = (
        f"\n# IDEA-{item_id}: {title}\n\n"
        "## Summary\n\n"
        "One or two sentences: what is this idea and what problem does it solve?\n\n"
        "## Motivation\n\n"
        "Why is this worth exploring? What gap or pain point does it address?\n\n"
        "## Open Questions\n\n"
        "- Question 1\n"
    )
    return dump_frontmatter(meta, body)


def run_next_id(
    repo: Path,
    *,
    slug: str,
    title: str,
    tags: list[str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Atomically claim the next NNNN ID under lock and create an idea stub."""
    cfg = load_config(repo)
    clean_slug = validate_slug(slug)
    clean_title = title.strip()
    if not clean_title:
        raise IpdError("INVALID_ARGS", "--title cannot be empty", EXIT_CONFLICT)
    clean_tags = [t.strip() for t in (tags or []) if t.strip()]

    if dry_run:
        current_id = read_next_id(repo)
        next_val = increment_id(current_id)
        idea_rel = f"{cfg.ideas_rel}/{current_id}-{clean_slug}.md"
        return {
            "dry_run": True,
            "id": current_id,
            "next_id": next_val,
            "slug": clean_slug,
            "title": clean_title,
            "idea_file": idea_rel,
        }

    lock_path = repo / ".ipd" / "nextid.lock"
    with acquire_lock(lock_path):
        current_id = read_next_id(repo)
        existing_idea, existing_plan = find_item_files(repo, current_id, cfg)
        if existing_idea or existing_plan:
            raise IpdError(
                "ID_CONFLICT",
                f"ID {current_id} already exists on disk; check .ipd/nextid",
                EXIT_CONFLICT,
            )
        next_val = increment_id(current_id)
        now = utc_now_iso()
        idea_path = cfg.ideas_dir(repo) / f"{current_id}-{clean_slug}.md"
        idea_path.parent.mkdir(parents=True, exist_ok=True)
        idea_path.write_text(
            build_idea_content(
                item_id=current_id,
                title=clean_title,
                now=now,
                tags=clean_tags,
            ),
            encoding="utf-8",
        )
        write_next_id(repo, next_val)

    rebuild_index(repo, cfg, dry_run=False)
    return {
        "dry_run": False,
        "id": current_id,
        "next_id": next_val,
        "slug": clean_slug,
        "title": clean_title,
        "idea_file": to_posix(idea_path, repo),
    }
