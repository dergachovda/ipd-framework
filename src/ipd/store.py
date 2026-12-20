"""Shared repository store, validation, and index/log generation."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from ipd import SCHEMA_VERSION
from ipd.config import IpdConfig, load_config
from ipd.errors import EXIT_CONFLICT, EXIT_IO, IpdError
from ipd.frontmatter import parse_frontmatter
from ipd.paths import to_posix, utc_now_iso

WORK_STATUSES = (
    "idea",
    "planned",
    "in_progress",
    "implemented",
    "dropped",
    "rejected",
    "wont_fix",
)
MUTABLE_SET_STATUSES = (
    "idea",
    "planned",
    "in_progress",
    "dropped",
    "rejected",
    "wont_fix",
)
TERMINAL_STATUSES = frozenset({"implemented", "dropped", "rejected", "wont_fix"})
ADR_STATUSES = ("accepted", "superseded")
SPEC_IMPACTS = ("none", "minor", "breaking")

_FILENAME_ID_RE = re.compile(r"^([0-9]{4})-(.+)\.md$")


def read_next_id(repo: Path) -> str:
    """Read and validate .ipd/nextid."""
    nextid_path = repo / ".ipd" / "nextid"
    if not nextid_path.exists():
        raise IpdError("INVALID_NEXTID", "Missing .ipd/nextid", EXIT_IO)
    val = nextid_path.read_text(encoding="utf-8").strip()
    if not re.match(r"^[0-9]{4}$", val) or val == "0000":
        raise IpdError("INVALID_NEXTID", f"Invalid .ipd/nextid value: {val!r}", EXIT_IO)
    return val


def write_next_id(repo: Path, next_id: str) -> None:
    """Write validated 4-digit nextid."""
    if not re.match(r"^[0-9]{4}$", next_id) or next_id == "0000":
        raise IpdError("INVALID_NEXTID", f"Invalid next_id value: {next_id!r}", EXIT_IO)
    nextid_path = repo / ".ipd" / "nextid"
    nextid_path.write_text(f"{next_id}\n", encoding="utf-8")


def increment_id(current_id: str) -> str:
    """Return the next 4-digit ID or raise EXIT_IO on 9999 overflow."""
    num = int(current_id) + 1
    if num > 9999:
        raise IpdError("ID_OVERFLOW", "IPD ID counter exceeded 9999", EXIT_IO)
    return f"{num:04d}"


def extract_slug(path: Path) -> str:
    """Strip leading NNNN- and .md from a work-item or ADR filename."""
    m = _FILENAME_ID_RE.match(path.name)
    if not m:
        raise IpdError("INVALID_FILENAME", f"Invalid IPD filename: {path.name}", EXIT_IO)
    return m.group(2)


def _find_single_by_id(directory: Path, item_id: str) -> Path | None:
    if not directory.is_dir():
        return None
    matches = sorted(directory.glob(f"{item_id}-*.md"))
    if len(matches) > 1:
        raise IpdError(
            "DUPLICATE_ID",
            f"Multiple files found for ID {item_id} in {to_posix(directory)}",
            EXIT_IO,
        )
    return matches[0] if matches else None


def find_item_files(
    repo: Path,
    item_id: str,
    cfg: IpdConfig | None = None,
) -> tuple[Path | None, Path | None]:
    """Return (idea_path, plan_path) for item_id."""
    active_cfg = cfg if cfg is not None else load_config(repo)
    return (
        _find_single_by_id(active_cfg.ideas_dir(repo), item_id),
        _find_single_by_id(active_cfg.plans_dir(repo), item_id),
    )


def find_adr_file(repo: Path, adr_dir: str, item_id: str) -> Path | None:
    """Return ADR path for item_id if present."""
    return _find_single_by_id(repo / adr_dir, item_id)


def _as_str_list(val: Any, field: str, path: Path) -> list[str]:
    if val is None:
        return []
    if not isinstance(val, list):
        raise IpdError("INVALID_FRONTMATTER", f"'{field}' must be a list in {path.name}", EXIT_IO)
    return [str(x) for x in val]


def _check_cycles(items_by_id: dict[str, dict[str, Any]]) -> None:
    """Detect parent/children cycles via DFS."""
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def visit(node_id: str) -> None:
        cur = state.get(node_id, 0)
        if cur == 1:
            raise IpdError("CYCLE_DETECTED", f"Decomposition cycle detected involving {node_id}", EXIT_CONFLICT)
        if cur == 2:
            return
        state[node_id] = 1
        item = items_by_id.get(node_id)
        if item is not None:
            for child_id in item.get("children", []):
                if child_id == node_id:
                    raise IpdError("CYCLE_DETECTED", f"Item {node_id} cannot be its own child", EXIT_CONFLICT)
                if child_id in items_by_id:
                    visit(child_id)
        state[node_id] = 2

    for item_id in items_by_id:
        if state.get(item_id, 0) == 0:
            visit(item_id)


def scan_adrs(repo: Path, adr_dir: str) -> list[dict[str, Any]]:
    """Scan ADR markdown files in adr_dir, validate metadata, and return sorted entries."""
    adrs_list: list[dict[str, Any]] = []
    adrs_by_id: dict[str, dict[str, Any]] = {}
    adr_root = repo / adr_dir
    if adr_root.is_dir():
        for path in sorted(adr_root.glob("*.md")):
            if path.name.startswith("0000-"):
                continue
            m = _FILENAME_ID_RE.match(path.name)
            if not m:
                continue
            file_id = m.group(1)
            if file_id in adrs_by_id:
                raise IpdError("DUPLICATE_ID", f"Duplicate ADR ID {file_id} in {adr_dir}", EXIT_IO)
            meta, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
            if meta.get("id") != file_id:
                raise IpdError(
                    "INVALID_FRONTMATTER",
                    f"ADR id {meta.get('id')!r} does not match filename {file_id} in {path.name}",
                    EXIT_IO,
                )
            status = meta.get("status")
            if status not in ADR_STATUSES:
                raise IpdError("INVALID_FRONTMATTER", f"Invalid ADR status {status!r} in {path.name}", EXIT_IO)
            spec_impact = meta.get("spec_impact", "none")
            if spec_impact not in SPEC_IMPACTS:
                raise IpdError(
                    "INVALID_FRONTMATTER",
                    f"Invalid spec_impact {spec_impact!r} in {path.name}",
                    EXIT_IO,
                )
            adr_entry: dict[str, Any] = {
                "id": file_id,
                "slug": m.group(2),
                "status": status,
                "title": str(meta.get("title", "")),
                "created": str(meta.get("created", "")),
                "tags": _as_str_list(meta.get("tags"), "tags", path),
                "symptoms": _as_str_list(meta.get("symptoms"), "symptoms", path),
                "verification": _as_str_list(meta.get("verification"), "verification", path),
                "spec_impact": spec_impact,
                "file": to_posix(path, repo),
            }
            if meta.get("supersedes"):
                adr_entry["supersedes"] = str(meta["supersedes"])
            if meta.get("superseded_by"):
                adr_entry["superseded_by"] = str(meta["superseded_by"])
            adrs_by_id[file_id] = adr_entry
            adrs_list.append(adr_entry)

    adrs_list.sort(key=lambda a: a["id"])
    return adrs_list


def scan_repository(repo: Path, cfg: IpdConfig) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Scan ideas, plans, and ADRs, validate metadata, and return (items, adrs)."""
    ideas_by_id: dict[str, tuple[Path, dict[str, Any]]] = {}
    plans_by_id: dict[str, tuple[Path, dict[str, Any]]] = {}

    for kind_expected, subdir, target_map in (
        ("idea", cfg.ideas_dir(repo), ideas_by_id),
        ("plan", cfg.plans_dir(repo), plans_by_id),
    ):
        if not subdir.is_dir():
            continue
        for path in sorted(subdir.glob("*.md")):
            if path.name.startswith("0000-"):
                continue
            m = _FILENAME_ID_RE.match(path.name)
            if not m:
                raise IpdError("INVALID_FILENAME", f"Invalid IPD filename: {to_posix(path, repo)}", EXIT_IO)
            file_id = m.group(1)
            if file_id in target_map:
                raise IpdError("DUPLICATE_ID", f"Duplicate ID {file_id} in {to_posix(subdir, repo)}", EXIT_IO)
            meta, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
            if meta.get("id") != file_id:
                raise IpdError(
                    "INVALID_FRONTMATTER",
                    f"Frontmatter id {meta.get('id')!r} does not match filename {file_id} in {path.name}",
                    EXIT_IO,
                )
            if meta.get("kind") != kind_expected:
                raise IpdError(
                    "INVALID_FRONTMATTER",
                    f"Expected kind={kind_expected!r} in {path.name}, got {meta.get('kind')!r}",
                    EXIT_IO,
                )
            status = meta.get("status")
            if status not in WORK_STATUSES:
                raise IpdError(
                    "INVALID_FRONTMATTER",
                    f"Invalid status {status!r} in {path.name}",
                    EXIT_IO,
                )
            target_map[file_id] = (path, meta)

    adrs_list = scan_adrs(repo, cfg.adr_dir)
    adrs_by_id = {adr["id"]: adr for adr in adrs_list}

    all_ids = sorted(set(ideas_by_id) | set(plans_by_id))
    items_by_id: dict[str, dict[str, Any]] = {}

    for item_id in all_ids:
        idea_entry = ideas_by_id.get(item_id)
        plan_entry = plans_by_id.get(item_id)

        if idea_entry and plan_entry:
            idea_path, idea_meta = idea_entry
            plan_path, plan_meta = plan_entry
            if idea_meta.get("status") != plan_meta.get("status"):
                raise IpdError(
                    "STATUS_MISMATCH",
                    f"Status mismatch for {item_id}: idea={idea_meta.get('status')!r}, plan={plan_meta.get('status')!r}",
                    EXIT_IO,
                )
            primary_path, primary_meta = plan_path, plan_meta
            slug = extract_slug(idea_path)
        elif idea_entry:
            primary_path, primary_meta = idea_entry
            slug = extract_slug(primary_path)
        else:
            assert plan_entry is not None
            primary_path, primary_meta = plan_entry
            slug = extract_slug(primary_path)

        item_dict: dict[str, Any] = {
            "id": item_id,
            "slug": slug,
            "status": str(primary_meta["status"]),
            "title": str(primary_meta.get("title", "")),
            "created": str(primary_meta.get("created", "")),
            "updated": str(primary_meta.get("updated", "")),
            "tags": _as_str_list(primary_meta.get("tags"), "tags", primary_path),
            "idea_file": to_posix(idea_entry[0], repo) if idea_entry else None,
            "plan_file": to_posix(plan_entry[0], repo) if plan_entry else None,
            "adr_file": adrs_by_id[item_id]["file"] if item_id in adrs_by_id else None,
        }
        if primary_meta.get("parent"):
            item_dict["parent"] = str(primary_meta["parent"])
        children = _as_str_list(primary_meta.get("children"), "children", primary_path)
        if children:
            item_dict["children"] = children
        if primary_meta.get("reason"):
            item_dict["reason"] = str(primary_meta["reason"])

        items_by_id[item_id] = item_dict

    _check_cycles(items_by_id)
    items_list = [items_by_id[k] for k in sorted(items_by_id)]
    adrs_list.sort(key=lambda a: a["id"])
    return items_list, adrs_list


def render_log_md(repo: Path, items: list[dict[str, Any]]) -> str:
    """Render deterministic .ipd/log.md table from scanned items."""
    lines = [
        "# IPD Log",
        "",
        "Generated by `ipd`. Do not edit manually.",
        "",
        "| ID | Status | Title | Parent | Files |",
        "|---|---|---|---|---|",
    ]
    ipd_dir = repo / ".ipd"
    for item in items:
        parent_col = item.get("parent") or "-"
        file_links: list[str] = []
        if item.get("idea_file"):
            rel = Path(os.path.relpath(repo / item["idea_file"], ipd_dir)).as_posix()
            file_links.append(f"[idea]({rel})")
        if item.get("plan_file"):
            rel = Path(os.path.relpath(repo / item["plan_file"], ipd_dir)).as_posix()
            file_links.append(f"[plan]({rel})")
        if item.get("adr_file"):
            rel = Path(os.path.relpath(repo / item["adr_file"], ipd_dir)).as_posix()
            file_links.append(f"[adr]({rel})")
        files_col = " · ".join(file_links) if file_links else "-"
        title_escaped = str(item.get("title", "")).replace("|", "\\|")
        lines.append(f"| {item['id']} | {item['status']} | {title_escaped} | {parent_col} | {files_col} |")
    return "\n".join(lines) + "\n"


def render_adr_index_md(adrs: list[dict[str, Any]]) -> str:
    """Render deterministic, IPD-agnostic <adr_dir>/index.md table from scanned ADRs."""
    lines = [
        "# Architecture Decision Records",
        "",
        "Index of architectural decisions recorded for this project.",
        "",
        "| ID | Status | Title | Spec Impact | File |",
        "|---|---|---|---|---|",
    ]
    for adr in adrs:
        title_escaped = str(adr.get("title", "")).replace("|", "\\|")
        filename = Path(str(adr.get("file", ""))).name
        lines.append(
            f"| {adr['id']} | {adr['status']} | {title_escaped} | {adr['spec_impact']} | [{filename}]({filename}) |"
        )
    return "\n".join(lines) + "\n"


def render_decisions_index_md(
    repo: Path,
    items: list[dict[str, Any]],
    adrs: list[dict[str, Any]],
    adr_dir: str,
) -> str:
    """Render deterministic .ipd/30_decisions/index.md mapping IPD items to canonical ADRs."""
    decisions_dir = repo / ".ipd" / "30_decisions"
    items_by_id = {item["id"]: item for item in items}
    lines = [
        "# IPD Decisions Index",
        "",
        f"Generated by `ipd`. Do not edit manually. Canonical ADRs live in `{adr_dir}/`.",
        "",
        "| ID | Status | Title | Spec Impact | IPD Artifacts | Canonical ADR |",
        "|---|---|---|---|---|---|",
    ]
    for adr in adrs:
        adr_id = adr["id"]
        item = items_by_id.get(adr_id, {})
        artifact_links: list[str] = []
        if item.get("idea_file"):
            rel = Path(os.path.relpath(repo / item["idea_file"], decisions_dir)).as_posix()
            artifact_links.append(f"[idea]({rel})")
        if item.get("plan_file"):
            rel = Path(os.path.relpath(repo / item["plan_file"], decisions_dir)).as_posix()
            artifact_links.append(f"[plan]({rel})")
        artifacts_col = " · ".join(artifact_links) if artifact_links else "-"

        adr_rel = Path(os.path.relpath(repo / adr["file"], decisions_dir)).as_posix()
        adr_filename = Path(str(adr.get("file", ""))).name
        title_escaped = str(adr.get("title", "")).replace("|", "\\|")
        lines.append(
            f"| {adr_id} | {adr['status']} | {title_escaped} | {adr['spec_impact']} | {artifacts_col} | [{adr_filename}]({adr_rel}) |"
        )
    return "\n".join(lines) + "\n"


def rebuild_index(repo: Path, cfg: IpdConfig, *, dry_run: bool = False) -> dict[str, Any]:
    """Scan repository, detect semantic drift, and write index.json, log.md, 30_decisions/index.md, and <adr_dir>/index.md unless dry_run."""
    items, adrs = scan_repository(repo, cfg)
    ipd_dir = repo / ".ipd"
    index_path = ipd_dir / "index.json"
    log_path = ipd_dir / "log.md"

    new_log = render_log_md(repo, items)
    new_index_comparable = {
        "schema_version": SCHEMA_VERSION,
        "items": items,
        "adrs": adrs,
    }

    ipd_drifted = False
    if not index_path.exists() or not log_path.exists():
        ipd_drifted = True
    else:
        try:
            existing_index = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing_index = None
        if not isinstance(existing_index, dict):
            ipd_drifted = True
        else:
            existing_comparable = {
                "schema_version": existing_index.get("schema_version"),
                "items": existing_index.get("items"),
                "adrs": existing_index.get("adrs"),
            }
            if existing_comparable != new_index_comparable:
                ipd_drifted = True
        if not ipd_drifted:
            existing_log = log_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            if existing_log != new_log:
                ipd_drifted = True

    decisions_index_path = ipd_dir / "30_decisions" / "index.md"
    decisions_index_drifted = False
    new_decisions_index: str | None = None
    if cfg.is_staged:
        new_decisions_index = render_decisions_index_md(repo, items, adrs, cfg.adr_dir)
        if not decisions_index_path.is_file():
            decisions_index_drifted = True
        else:
            existing_decisions_index = decisions_index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            if existing_decisions_index != new_decisions_index:
                decisions_index_drifted = True
        if decisions_index_drifted:
            ipd_drifted = True

    adr_root = repo / cfg.adr_dir
    adr_index_path = adr_root / "index.md"
    adr_index_drifted = False
    new_adr_index: str | None = None
    if adr_root.is_dir():
        new_adr_index = render_adr_index_md(adrs)
        if not adr_index_path.is_file():
            adr_index_drifted = True
        else:
            existing_adr_index = adr_index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            if existing_adr_index != new_adr_index:
                adr_index_drifted = True

    if not dry_run:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": utc_now_iso(),
            "items": items,
            "adrs": adrs,
        }
        index_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        log_path.write_text(new_log, encoding="utf-8")
        if new_decisions_index is not None:
            decisions_index_path.parent.mkdir(parents=True, exist_ok=True)
            decisions_index_path.write_text(new_decisions_index, encoding="utf-8")
        if new_adr_index is not None:
            adr_index_path.write_text(new_adr_index, encoding="utf-8")

    return {
        "items_count": len(items),
        "adrs_count": len(adrs),
        "drifted": ipd_drifted or adr_index_drifted,
        "ipd_drifted": ipd_drifted,
        "decisions_index_drifted": decisions_index_drifted,
        "adr_index_drifted": adr_index_drifted,
        "index_path": to_posix(index_path, repo),
        "log_path": to_posix(log_path, repo),
        "decisions_index_path": to_posix(decisions_index_path, repo) if cfg.is_staged else None,
        "adr_index_path": to_posix(adr_index_path, repo) if adr_root.is_dir() else None,
    }
