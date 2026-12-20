"""Implementation of 'ipd close'."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_CONFLICT, IpdError
from ipd.frontmatter import dump_frontmatter, parse_frontmatter
from ipd.paths import normalize_id, to_posix, utc_now_iso
from ipd.store import (
    SPEC_IMPACTS,
    TERMINAL_STATUSES,
    extract_slug,
    find_adr_file,
    find_item_files,
    rebuild_index,
    scan_repository,
)


def _build_adr_content(
    *,
    item_id: str,
    title: str,
    now: str,
    tags: list[str],
    spec_impact: str,
    supersedes: str | None,
) -> str:
    meta: dict[str, str | list[str]] = {
        "id": item_id,
        "status": "accepted",
        "title": title,
        "created": now,
        "tags": tags,
        "symptoms": [],
        "verification": [],
        "spec_impact": spec_impact,
    }
    if supersedes:
        meta["supersedes"] = supersedes

    body = (
        f"\n# ADR-{item_id}: {title}\n\n"
        "## Context\n\n"
        "What situation or problem prompted this decision?\n\n"
        "## Decision\n\n"
        "What was decided and why?\n\n"
        "## Alternatives Considered\n\n"
        "- **Option A** — why it was not chosen\n\n"
        "## Consequences\n\n"
        "What becomes easier or harder? Any follow-up actions?\n\n"
        "## Learnings\n\n"
        "Patterns, pitfalls, or reusable insights discovered during this work.\n"
    )
    return dump_frontmatter(meta, body)


def run_close(
    repo: Path,
    *,
    item_id: str,
    title: str,
    spec_impact: str = "none",
    supersedes: str | None = None,
    tags: list[str] | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Write final ADR, mark work item implemented, and rebuild index."""
    cfg = load_config(repo)
    clean_id = normalize_id(item_id)
    clean_title = title.strip()
    if not clean_title:
        raise IpdError("INVALID_ARGS", "--title cannot be empty", EXIT_CONFLICT)
    if spec_impact not in SPEC_IMPACTS:
        raise IpdError("INVALID_ARGS", f"Invalid --spec-impact {spec_impact!r}; expected {SPEC_IMPACTS}", EXIT_CONFLICT)

    clean_supersedes = normalize_id(supersedes) if supersedes else None
    if clean_supersedes == clean_id:
        raise IpdError("INVALID_ARGS", "An ADR cannot supersede itself", EXIT_CONFLICT)

    idea_path, plan_path = find_item_files(repo, clean_id, cfg)
    if idea_path is None and plan_path is None:
        raise IpdError("NOT_FOUND", f"Work item {clean_id} not found", EXIT_CONFLICT)

    existing_adr = find_adr_file(repo, cfg.adr_dir, clean_id)
    if existing_adr is not None:
        raise IpdError("ADR_EXISTS", f"ADR for {clean_id} already exists: {to_posix(existing_adr, repo)}", EXIT_CONFLICT)

    items, _ = scan_repository(repo, cfg)
    by_id = {it["id"]: it for it in items}
    item_entry = by_id.get(clean_id, {})
    child_ids = item_entry.get("children", [])
    open_children = [
        cid for cid in child_ids if by_id.get(cid, {}).get("status") not in TERMINAL_STATUSES
    ]
    if open_children and not force:
        raise IpdError(
            "OPEN_CHILDREN",
            f"Cannot close {clean_id}; open children remain: {', '.join(open_children)} (pass --force to override)",
            EXIT_CONFLICT,
        )

    old_adr_path: Path | None = None
    if clean_supersedes:
        old_adr_path = find_adr_file(repo, cfg.adr_dir, clean_supersedes)
        if old_adr_path is None:
            raise IpdError("NOT_FOUND", f"Superseded ADR {clean_supersedes} not found", EXIT_CONFLICT)

    primary_path = plan_path or idea_path
    assert primary_path is not None
    slug = extract_slug(primary_path)
    adr_path = repo / cfg.adr_dir / f"{clean_id}-{slug}.md"
    clean_tags = [t.strip() for t in (tags or []) if t.strip()]
    now = utc_now_iso()

    if not dry_run:
        adr_path.parent.mkdir(parents=True, exist_ok=True)
        adr_path.write_text(
            _build_adr_content(
                item_id=clean_id,
                title=clean_title,
                now=now,
                tags=clean_tags,
                spec_impact=spec_impact,
                supersedes=clean_supersedes,
            ),
            encoding="utf-8",
        )

        for path in (idea_path, plan_path):
            if path is None:
                continue
            meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
            meta["status"] = "implemented"
            meta["updated"] = now
            path.write_text(dump_frontmatter(meta, body), encoding="utf-8")

        if old_adr_path is not None:
            # Immutable prose body: only update frontmatter status and superseded_by
            old_meta, old_body = parse_frontmatter(old_adr_path.read_text(encoding="utf-8"))
            old_meta["status"] = "superseded"
            old_meta["superseded_by"] = clean_id
            old_adr_path.write_text(dump_frontmatter(old_meta, old_body), encoding="utf-8")

        rebuild_index(repo, cfg, dry_run=False)

    return {
        "dry_run": dry_run,
        "id": clean_id,
        "status": "implemented",
        "adr_file": to_posix(adr_path, repo),
        "spec_impact": spec_impact,
        "supersedes": clean_supersedes,
        "forced": bool(force and open_children),
    }
