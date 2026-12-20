"""Implementation of 'ipd split'."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from ipd.commands.next_id_cmd import build_idea_content
from ipd.commands.plan_cmd import build_plan_content
from ipd.config import load_config
from ipd.errors import EXIT_CONFLICT, EXIT_IO, IpdError
from ipd.frontmatter import dump_frontmatter, parse_frontmatter
from ipd.lock import acquire_lock
from ipd.paths import normalize_id, to_posix, utc_now_iso, validate_slug
from ipd.store import TERMINAL_STATUSES, find_item_files, increment_id, read_next_id, rebuild_index, write_next_id


def _parse_child_flag(raw: str) -> dict[str, Any]:
    if ":" not in raw:
        raise IpdError("INVALID_ARGS", f"Invalid --child {raw!r}; expected '<slug>:<title>'", EXIT_CONFLICT)
    slug_raw, title_raw = raw.split(":", 1)
    slug = validate_slug(slug_raw)
    title = title_raw.strip()
    if not title:
        raise IpdError("INVALID_ARGS", f"Empty title in --child {raw!r}", EXIT_CONFLICT)
    return {"slug": slug, "title": title, "tags": []}


def _load_from_json(source: str) -> list[dict[str, Any]]:
    try:
        raw_text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
        parsed = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        raise IpdError("INVALID_ARGS", f"Failed to read --from-json {source!r}: {exc}", EXIT_CONFLICT) from exc

    entries = parsed.get("children") if isinstance(parsed, dict) else parsed
    if not isinstance(entries, list):
        raise IpdError("INVALID_ARGS", "--from-json must be a JSON list or {'children': [...]}", EXIT_CONFLICT)

    out: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise IpdError("INVALID_ARGS", "Each child entry in --from-json must be an object", EXIT_CONFLICT)
        slug = validate_slug(str(entry.get("slug", "")))
        title = str(entry.get("title", "")).strip()
        if not title:
            raise IpdError("INVALID_ARGS", f"Missing/empty title for child {slug!r}", EXIT_CONFLICT)
        tags_raw = entry.get("tags", [])
        if not isinstance(tags_raw, list):
            raise IpdError("INVALID_ARGS", f"tags must be a list for child {slug!r}", EXIT_CONFLICT)
        out.append({"slug": slug, "title": title, "tags": [str(t).strip() for t in tags_raw if str(t).strip()]})
    return out


def run_split(
    repo: Path,
    *,
    parent_id: str,
    child_specs: list[str] | None = None,
    kind: str = "idea",
    from_json: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Decompose a non-terminal parent item into flat NNNN child items atomically."""
    cfg = load_config(repo)
    clean_parent = normalize_id(parent_id)
    if kind not in ("idea", "plan"):
        raise IpdError("INVALID_ARGS", f"Invalid --kind {kind!r}; expected 'idea' or 'plan'", EXIT_CONFLICT)

    children_input: list[dict[str, Any]] = []
    for raw in child_specs or []:
        children_input.append(_parse_child_flag(raw))
    if from_json:
        children_input.extend(_load_from_json(from_json))

    if not children_input:
        raise IpdError("INVALID_ARGS", "At least one --child or --from-json entry is required", EXIT_CONFLICT)

    seen_slugs: set[str] = set()
    for child in children_input:
        if child["slug"] in seen_slugs:
            raise IpdError("INVALID_ARGS", f"Duplicate child slug in batch: {child['slug']!r}", EXIT_CONFLICT)
        seen_slugs.add(child["slug"])

    parent_idea, parent_plan = find_item_files(repo, clean_parent, cfg)
    if parent_idea is None and parent_plan is None:
        raise IpdError("NOT_FOUND", f"Parent item {clean_parent} not found", EXIT_CONFLICT)

    primary_path = parent_plan or parent_idea
    assert primary_path is not None
    primary_meta, _ = parse_frontmatter(primary_path.read_text(encoding="utf-8"))
    parent_status = str(primary_meta.get("status", ""))
    if parent_status in TERMINAL_STATUSES:
        raise IpdError(
            "ALREADY_TERMINAL",
            f"Cannot split {clean_parent}; status is {parent_status!r}",
            EXIT_CONFLICT,
        )

    if dry_run:
        cursor = read_next_id(repo)
        preview_children: list[dict[str, Any]] = []
        for child in children_input:
            cid = cursor
            cursor = increment_id(cursor)
            preview_children.append(
                {
                    "id": cid,
                    "slug": child["slug"],
                    "title": child["title"],
                    "parent": clean_parent,
                    "idea_file": f"{cfg.ideas_rel}/{cid}-{child['slug']}.md",
                    "plan_file": f"{cfg.plans_rel}/{cid}-{child['slug']}.md" if kind == "plan" else None,
                }
            )
        return {
            "dry_run": True,
            "parent": clean_parent,
            "kind": kind,
            "next_id": cursor,
            "children": preview_children,
        }

    lock_path = repo / ".ipd" / "nextid.lock"
    created_children: list[dict[str, Any]] = []
    now = utc_now_iso()

    with acquire_lock(lock_path):
        cursor = read_next_id(repo)
        allocated: list[tuple[str, dict[str, Any]]] = []
        for child in children_input:
            cid = cursor
            ex_idea, ex_plan = find_item_files(repo, cid, cfg)
            if ex_idea or ex_plan:
                raise IpdError("ID_CONFLICT", f"ID {cid} already exists on disk", EXIT_CONFLICT)
            allocated.append((cid, child))
            cursor = increment_id(cursor)

        child_status = "planned" if kind == "plan" else "idea"
        for cid, child in allocated:
            idea_path = cfg.ideas_dir(repo) / f"{cid}-{child['slug']}.md"
            idea_path.parent.mkdir(parents=True, exist_ok=True)
            idea_path.write_text(
                build_idea_content(
                    item_id=cid,
                    title=child["title"],
                    now=now,
                    tags=child["tags"],
                    parent=clean_parent,
                    status=child_status,
                ),
                encoding="utf-8",
            )
            plan_rel: str | None = None
            if kind == "plan":
                plan_path = cfg.plans_dir(repo) / f"{cid}-{child['slug']}.md"
                plan_path.parent.mkdir(parents=True, exist_ok=True)
                plan_path.write_text(
                    build_plan_content(
                        item_id=cid,
                        title=child["title"],
                        status="planned",
                        created=now,
                        updated=now,
                        tags=child["tags"],
                        parent=clean_parent,
                    ),
                    encoding="utf-8",
                )
                plan_rel = to_posix(plan_path, repo)

            created_children.append(
                {
                    "id": cid,
                    "slug": child["slug"],
                    "title": child["title"],
                    "parent": clean_parent,
                    "idea_file": to_posix(idea_path, repo),
                    "plan_file": plan_rel,
                }
            )

        new_child_ids = [c["id"] for c in created_children]
        for p_path in (parent_idea, parent_plan):
            if p_path is None:
                continue
            p_meta, p_body = parse_frontmatter(p_path.read_text(encoding="utf-8"))
            existing_children = p_meta.get("children", [])
            if not isinstance(existing_children, list):
                raise IpdError("INVALID_FRONTMATTER", f"'children' must be a list in {p_path.name}", EXIT_IO)
            p_meta["children"] = [*[str(x) for x in existing_children], *new_child_ids]
            p_meta["updated"] = now
            p_path.write_text(dump_frontmatter(p_meta, p_body), encoding="utf-8")

        write_next_id(repo, cursor)

    rebuild_index(repo, cfg, dry_run=False)
    return {
        "dry_run": False,
        "parent": clean_parent,
        "kind": kind,
        "next_id": cursor,
        "children": created_children,
    }
