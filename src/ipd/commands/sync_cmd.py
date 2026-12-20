"""Implementation of 'ipd sync'."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ipd.config import load_config
from ipd.errors import EXIT_IO, IpdError
from ipd.store import rebuild_index


def run_sync(
    repo: Path,
    *,
    check: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Regenerate .ipd/index.json and .ipd/log.md from YAML frontmatter, or check for drift."""
    cfg = load_config(repo)
    result = rebuild_index(repo, cfg, dry_run=(check or dry_run))

    if check and result["drifted"]:
        decisions_msg = ", .ipd/30_decisions/index.md," if cfg.is_staged else ""
        raise IpdError(
            "DRIFT_DETECTED",
            f"Index or log drift detected; run 'ipd sync' to regenerate .ipd/index.json, .ipd/log.md{decisions_msg} and <adr_dir>/index.md",
            EXIT_IO,
        )

    return {
        "dry_run": dry_run,
        "check": check,
        **result,
    }
