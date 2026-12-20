"""Implementation of 'ipd doctor' and shared repository health inspection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ipd.config import IpdConfig, load_config
from ipd.errors import IpdError
from ipd.lock import inspect_lock
from ipd.store import read_next_id, rebuild_index


def _record_check(
    checks: list[dict[str, str]],
    issues: list[dict[str, str]],
    *,
    name: str,
    category: str,
    ok: bool,
    path: str,
    message: str,
    severity: str = "error",
    fix_hint: str = "",
) -> None:
    checks.append(
        {
            "name": name,
            "category": category,
            "status": "pass" if ok else "fail",
            "path": path,
            "message": message,
        }
    )
    if not ok:
        issues.append(
            {
                "name": name,
                "category": category,
                "severity": severity,
                "path": path,
                "message": message,
                "fix_hint": fix_hint,
            }
        )


def _has_markdown_heading(text: str) -> bool:
    return any(line.lstrip().startswith("# ") and len(line.lstrip()) > 2 for line in text.splitlines())


def inspect_repo_health(repo: Path) -> dict[str, Any]:
    """Run read-only health diagnostics across .ipd/ and project-truth artifacts."""
    checks: list[dict[str, str]] = []
    issues: list[dict[str, str]] = []

    ipd_dir = repo / ".ipd"
    ipd_exists = ipd_dir.is_dir()
    _record_check(
        checks,
        issues,
        name="ipd.dir",
        category="ipd",
        ok=ipd_exists,
        path=".ipd",
        message=".ipd/ directory exists" if ipd_exists else "Missing .ipd/ directory",
        severity="error",
        fix_hint="ipd init",
    )

    cfg: IpdConfig | None = None
    try:
        cfg = load_config(repo)
        _record_check(
            checks,
            issues,
            name="ipd.config",
            category="ipd",
            ok=True,
            path=".ipd/config.json",
            message="Valid .ipd/config.json",
        )
    except IpdError as exc:
        _record_check(
            checks,
            issues,
            name="ipd.config",
            category="ipd",
            ok=False,
            path=".ipd/config.json",
            message=exc.message,
            severity="error",
            fix_hint="ipd init",
        )

    try:
        next_id = read_next_id(repo)
        _record_check(
            checks,
            issues,
            name="ipd.nextid",
            category="ipd",
            ok=True,
            path=".ipd/nextid",
            message=f"Valid nextid ({next_id})",
        )
    except IpdError as exc:
        _record_check(
            checks,
            issues,
            name="ipd.nextid",
            category="ipd",
            ok=False,
            path=".ipd/nextid",
            message=exc.message,
            severity="error",
            fix_hint="ipd init",
        )

    ideas_ok = (ipd_dir / "ideas").is_dir()
    plans_ok = (ipd_dir / "plans").is_dir()
    subdirs_ok = ideas_ok and plans_ok
    _record_check(
        checks,
        issues,
        name="ipd.subdirs",
        category="ipd",
        ok=subdirs_ok,
        path=".ipd",
        message=".ipd/ideas and .ipd/plans exist" if subdirs_ok else "Missing .ipd/ideas or .ipd/plans",
        severity="error",
        fix_hint="ipd init",
    )

    if cfg is not None:
        try:
            sync_info = rebuild_index(repo, cfg, dry_run=True)
            drifted = bool(sync_info.get("drifted"))
            _record_check(
                checks,
                issues,
                name="ipd.index",
                category="ipd",
                ok=not drifted,
                path=".ipd/index.json",
                message="Index and log match frontmatter" if not drifted else "Index or log drift detected",
                severity="error",
                fix_hint="ipd sync" if drifted else "",
            )
        except IpdError as exc:
            _record_check(
                checks,
                issues,
                name="ipd.index",
                category="ipd",
                ok=False,
                path=".ipd/index.json",
                message=exc.message,
                severity="error",
                fix_hint="ipd sync",
            )

    lock_info = inspect_lock(ipd_dir / "nextid.lock")
    stale_lock = lock_info is not None and bool(lock_info.get("stale"))
    _record_check(
        checks,
        issues,
        name="ipd.locks",
        category="ipd",
        ok=not stale_lock,
        path=".ipd/nextid.lock",
        message="Stale .ipd/nextid.lock detected" if stale_lock else "No stale locks",
        severity="error",
        fix_hint="ipd status" if stale_lock else "",
    )

    if cfg is not None and (repo / ".git").exists():
        if cfg.storage_mode == "local":
            exclude_path = repo / ".git" / "info" / "exclude"
            ok = exclude_path.is_file() and any(
                line.strip() == ".ipd/" for line in exclude_path.read_text(encoding="utf-8").splitlines()
            )
            _record_check(
                checks,
                issues,
                name="ipd.git_ignore",
                category="ipd",
                ok=ok,
                path=".git/info/exclude",
                message=".ipd/ excluded in .git/info/exclude" if ok else "Missing '.ipd/' in .git/info/exclude",
                severity="error",
                fix_hint="ipd init",
            )
        else:
            gitignore_path = repo / ".gitignore"
            ok = gitignore_path.is_file() and any(
                line.strip() == ".ipd/nextid.lock" for line in gitignore_path.read_text(encoding="utf-8").splitlines()
            )
            _record_check(
                checks,
                issues,
                name="ipd.git_ignore",
                category="ipd",
                ok=ok,
                path=".gitignore",
                message=".ipd/nextid.lock ignored in .gitignore" if ok else "Missing '.ipd/nextid.lock' in .gitignore",
                severity="error",
                fix_hint="ipd init --committed",
            )

    adr_dir = cfg.adr_dir if cfg is not None else "docs/adr"

    agents_path = repo / "AGENTS.md"
    if not agents_path.is_file():
        _record_check(
            checks,
            issues,
            name="project.agents",
            category="project",
            ok=False,
            path="AGENTS.md",
            message="Missing AGENTS.md",
            severity="warning",
            fix_hint="ipd init --agents",
        )
    else:
        content = agents_path.read_text(encoding="utf-8")
        valid = bool(content.strip()) and _has_markdown_heading(content)
        _record_check(
            checks,
            issues,
            name="project.agents",
            category="project",
            ok=valid,
            path="AGENTS.md",
            message="Valid AGENTS.md" if valid else "AGENTS.md must be non-empty and contain a '# ' heading",
            severity="error",
        )

    spec_path = repo / "SPEC.md"
    if not spec_path.is_file():
        _record_check(
            checks,
            issues,
            name="project.spec",
            category="project",
            ok=False,
            path="SPEC.md",
            message="Missing SPEC.md",
            severity="warning",
            fix_hint="ipd init --spec",
        )
    else:
        content = spec_path.read_text(encoding="utf-8")
        valid = bool(content.strip()) and _has_markdown_heading(content)
        _record_check(
            checks,
            issues,
            name="project.spec",
            category="project",
            ok=valid,
            path="SPEC.md",
            message="Valid SPEC.md" if valid else "SPEC.md must be non-empty and contain a '# ' heading",
            severity="error",
        )

    readme_path = repo / "README.md"
    if not readme_path.is_file():
        _record_check(
            checks,
            issues,
            name="project.readme",
            category="project",
            ok=False,
            path="README.md",
            message="Missing README.md",
            severity="warning",
            fix_hint="ipd init --readme",
        )
    else:
        valid = bool(readme_path.read_text(encoding="utf-8").strip())
        _record_check(
            checks,
            issues,
            name="project.readme",
            category="project",
            ok=valid,
            path="README.md",
            message="Valid README.md" if valid else "README.md is empty",
            severity="error",
        )

    adr_exists = (repo / adr_dir).is_dir()
    _record_check(
        checks,
        issues,
        name="project.adr_dir",
        category="project",
        ok=adr_exists,
        path=adr_dir,
        message=f"ADR directory {adr_dir} exists" if adr_exists else f"Missing ADR directory {adr_dir}",
        severity="warning",
        fix_hint="ipd init --adr",
    )

    ipd_ok = not any(issue["category"] == "ipd" for issue in issues)
    project_ok = not any(issue["category"] == "project" for issue in issues)
    return {
        "healthy": ipd_ok and project_ok,
        "ipd_ok": ipd_ok,
        "project_ok": project_ok,
        "checks": checks,
        "issues": issues,
    }


def run_doctor(repo: Path) -> dict[str, Any]:
    """Run read-only repository health diagnostics."""
    return inspect_repo_health(repo)
