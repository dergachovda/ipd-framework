"""Implementation of 'ipd plan'."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_CONFLICT, IpdError
from ipd.frontmatter import dump_frontmatter, parse_frontmatter
from ipd.paths import normalize_id, to_posix, utc_now_iso
from ipd.store import TERMINAL_STATUSES, extract_slug, find_item_files, rebuild_index


def build_plan_content(
    *,
    item_id: str,
    title: str,
    status: str,
    created: str,
    updated: str,
    tags: list[str],
    parent: str | None = None,
    children: list[str] | None = None,
) -> str:
    """Build YAML frontmatter + markdown body for a plan file."""
    meta: dict[str, str | list[str]] = {
        "id": item_id,
        "kind": "plan",
        "status": status,
        "title": title,
        "created": created,
        "updated": updated,
        "tags": tags,
    }
    if parent:
        meta["parent"] = parent
    if children:
        meta["children"] = children

    body = (
        f"\n# PLAN-{item_id}: {title}\n\n"
        "## Goal\n\n"
        "One or two sentences: what does this plan achieve and why?\n\n"
        "## Steps\n\n"
        "- [ ] Step one\n"
        "- [ ] Step two\n\n"
        "## Verification / Acceptance Criteria\n\n"
        "- [ ] Exact test, lint, or build command proving completion\n\n"
        "## Notes\n\n"
        "Constraints, open questions, or execution context.\n"
    )
    return dump_frontmatter(meta, body)


def run_plan(
    repo: Path,
    *,
    item_id: str,
    start: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Create <plans_dir>/<NNNN>-<slug>.md for an existing idea and sync status."""
    cfg = load_config(repo)
    clean_id = normalize_id(item_id)
    idea_path, plan_path = find_item_files(repo, clean_id, cfg)
    if idea_path is None:
        raise IpdError("NOT_FOUND", f"Idea {clean_id} not found", EXIT_CONFLICT)
    if plan_path is not None:
        raise IpdError("PLAN_EXISTS", f"Plan for {clean_id} already exists: {to_posix(plan_path, repo)}", EXIT_CONFLICT)

    idea_meta, idea_body = parse_frontmatter(idea_path.read_text(encoding="utf-8"))
    cur_status = str(idea_meta.get("status", ""))
    if cur_status in TERMINAL_STATUSES:
        raise IpdError("ALREADY_TERMINAL", f"Cannot plan {clean_id}; status is {cur_status!r}", EXIT_CONFLICT)

    new_status = "in_progress" if start else "planned"
    slug = extract_slug(idea_path)
    target_plan = cfg.plans_dir(repo) / f"{clean_id}-{slug}.md"
    now = utc_now_iso()

    if not dry_run:
        tags = [str(t) for t in idea_meta.get("tags", [])] if isinstance(idea_meta.get("tags"), list) else []
        parent = str(idea_meta["parent"]) if idea_meta.get("parent") else None
        children = (
            [str(c) for c in idea_meta["children"]]
            if isinstance(idea_meta.get("children"), list) and idea_meta["children"]
            else None
        )
        target_plan.parent.mkdir(parents=True, exist_ok=True)
        target_plan.write_text(
            build_plan_content(
                item_id=clean_id,
                title=str(idea_meta.get("title", "")),
                status=new_status,
                created=now,
                updated=now,
                tags=tags,
                parent=parent,
                children=children,
            ),
            encoding="utf-8",
        )
        idea_meta["status"] = new_status
        idea_meta["updated"] = now
        idea_path.write_text(dump_frontmatter(idea_meta, idea_body), encoding="utf-8")
        rebuild_index(repo, cfg, dry_run=False)

    return {
        "dry_run": dry_run,
        "id": clean_id,
        "status": new_status,
        "idea_file": to_posix(idea_path, repo),
        "plan_file": to_posix(target_plan, repo),
    }
