"""Shared harness registration, skill linking, and legacy v1 cleanup."""

from __future__ import annotations

import argparse
import importlib.resources
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Sequence

from ipd import SCHEMA_VERSION, __version__
from ipd.envelope import emit_output, error_envelope, success_envelope
from ipd.errors import EXIT_CONFLICT, EXIT_IO, EXIT_OK, IpdError
from ipd.paths import to_posix

LEGACY_V1_SKILLS = ("init-ipd", "ipd-upgrade", "ipd-upgrade-repo")


def default_ipd_home(home: Path | None = None) -> Path:
    """Return the user-level IPD directory (~/.ipd)."""
    base = home if home is not None else Path.home()
    return base / ".ipd"


def default_tool_dir(home: Path | None = None) -> Path:
    """Return the isolated uv tool environment directory (~/.ipd/tool)."""
    return default_ipd_home(home) / "tool"


def default_bin_dir(home: Path | None = None) -> Path:
    """Return the standalone CLI binary directory (~/.ipd/bin)."""
    return default_ipd_home(home) / "bin"


def default_version_file(home: Path | None = None) -> Path:
    """Return the plain-text installed version reference path (~/.ipd/VERSION)."""
    return default_ipd_home(home) / "VERSION"


def write_installed_version(home: Path | None = None, *, dry_run: bool = False) -> Path:
    """Write the installed ipd CLI version to ~/.ipd/VERSION."""
    target = default_version_file(home).expanduser().resolve()
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"{__version__}\n", encoding="utf-8")
    return target


def default_harnesses_config_path(home: Path | None = None) -> Path:
    """Return IPD_HARNESSES_CONFIG if set, else ~/.ipd/harnesses.json."""
    override = os.environ.get("IPD_HARNESSES_CONFIG", "").strip()
    if override:
        return Path(override).expanduser()
    return default_ipd_home(home) / "harnesses.json"


def default_skill_store_dir(home: Path | None = None) -> Path:
    """Return the canonical user-owned skill directory (~/.ipd/skills/ipd)."""
    return default_ipd_home(home) / "skills" / "ipd"


def read_bundled_skill_text() -> str:
    """Read the thin ipd SKILL.md bundled inside the ipd package."""
    try:
        resource = importlib.resources.files("ipd").joinpath("assets", "skills", "ipd", "SKILL.md")
        return resource.read_text(encoding="utf-8")
    except (OSError, FileNotFoundError, ModuleNotFoundError) as exc:
        raise IpdError("FS_ERROR", f"Bundled ipd SKILL.md missing from package: {exc}", EXIT_IO) from exc


def materialize_bundled_skill(
    dest: Path | None = None,
    *,
    home: Path | None = None,
    dry_run: bool = False,
) -> Path:
    """Write the bundled thin ipd skill into ~/.ipd/skills/ipd (or dest)."""
    target = (dest if dest is not None else default_skill_store_dir(home)).expanduser().resolve()
    text = read_bundled_skill_text()
    if not dry_run:
        target.mkdir(parents=True, exist_ok=True)
        (target / "SKILL.md").write_text(text, encoding="utf-8")
    return target


def default_harness_targets(home: Path | None = None) -> dict[str, Path]:
    """Return default user-level skill target paths for supported harnesses."""
    base = home if home is not None else Path.home()
    return {
        "copilot": base / ".copilot" / "skills" / "ipd",
        "claude": base / ".claude" / "skills" / "ipd",
        "antigravity": base / ".gemini" / "config" / "skills" / "ipd",
    }


def refresh_harness_link(source: Path, target: Path) -> str:
    """Atomically symlink target -> source, falling back to copy on Windows/WSL."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_link = target.parent / f".{target.name}.tmp-{os.getpid()}"
    try:
        if tmp_link.exists() or tmp_link.is_symlink():
            if tmp_link.is_dir() and not tmp_link.is_symlink():
                shutil.rmtree(tmp_link)
            else:
                tmp_link.unlink()
        os.symlink(source, tmp_link, target_is_directory=source.is_dir())
        if target.exists() and target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        os.replace(tmp_link, target)
        return "symlink"
    except OSError:
        if tmp_link.exists() or tmp_link.is_symlink():
            tmp_link.unlink(missing_ok=True)
        if target.is_symlink() or target.is_file():
            target.unlink(missing_ok=True)
        elif target.is_dir():
            shutil.rmtree(target)
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
        return "copy"


def load_harnesses_config(
    home: Path | None = None,
    *,
    cfg_path: Path | None = None,
) -> tuple[Path, list[dict[str, Any]]]:
    """Load harness entries from ~/.ipd/harnesses.json (or override)."""
    resolved = cfg_path if cfg_path is not None else default_harnesses_config_path(home)
    if not resolved.exists():
        return resolved, []
    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IpdError("INVALID_CONFIG", f"Failed to parse {to_posix(resolved)}: {exc}", EXIT_IO) from exc

    entries = raw.get("harnesses", []) if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        raise IpdError("INVALID_CONFIG", f"Invalid harnesses format in {to_posix(resolved)}", EXIT_IO)
    return resolved, [e for e in entries if isinstance(e, dict)]


def save_harnesses_config(cfg_path: Path, entries: list[dict[str, Any]]) -> None:
    """Write ~/.ipd/harnesses.json with schema_version and POSIX-normalized paths."""
    normalized: list[dict[str, Any]] = []
    for entry in entries:
        item = dict(entry)
        if "source" in item and item["source"] is not None:
            item["source"] = Path(str(item["source"])).as_posix()
        if "target" in item and item["target"] is not None:
            item["target"] = Path(str(item["target"])).as_posix()
        normalized.append(item)

    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "harnesses": normalized,
    }
    cfg_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink(missing_ok=True)
    elif path.is_dir():
        shutil.rmtree(path)


def register_and_install_harnesses(
    source: Path | None = None,
    *,
    harness_names: Sequence[str] | None = None,
    home: Path | None = None,
    cfg_path: Path | None = None,
    remove_legacy_v1: bool = True,
    refresh_only: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Install/link thin ipd skill for selected harnesses and record ~/.ipd/harnesses.json."""
    if source is None:
        resolved_source = materialize_bundled_skill(home=home, dry_run=dry_run)
    else:
        resolved_source = source.expanduser().resolve()
        if not resolved_source.exists():
            raise IpdError("FS_ERROR", f"Skill source does not exist: {to_posix(resolved_source)}", EXIT_IO)

    targets = default_harness_targets(home)
    if harness_names is not None:
        unknown = [name for name in harness_names if name not in targets]
        if unknown:
            raise IpdError(
                "INVALID_ARGS",
                f"Unknown harness name(s): {', '.join(unknown)}; expected {', '.join(targets)}",
                EXIT_CONFLICT,
            )

    resolved_cfg, existing_entries = load_harnesses_config(home, cfg_path=cfg_path)

    if refresh_only:
        selected_set = set(harness_names) if harness_names is not None else None
        installed: list[dict[str, str]] = []
        merged_entries: list[dict[str, Any]] = []

        for entry in existing_entries:
            name = str(entry.get("name", "unknown"))
            target_raw = entry.get("target")
            if not target_raw or (selected_set is not None and name not in selected_set):
                merged_entries.append(entry)
                continue

            target = Path(str(target_raw)).expanduser()
            if source is None and name in targets:
                entry_source = resolved_source
            elif source is not None:
                entry_source = resolved_source
            else:
                src_raw = entry.get("source")
                if not src_raw:
                    raise IpdError("FS_ERROR", f"Harness source missing for {name}: <unset>", EXIT_IO)
                candidate = Path(str(src_raw)).expanduser()
                if not candidate.exists():
                    raise IpdError("FS_ERROR", f"Harness source missing for {name}: {to_posix(candidate)}", EXIT_IO)
                entry_source = candidate.resolve()

            method = "dry_run" if dry_run else refresh_harness_link(entry_source, target)
            installed.append(
                {
                    "name": name,
                    "source": to_posix(entry_source),
                    "target": to_posix(target),
                    "method": method,
                }
            )
            merged_entries.append(
                {
                    **entry,
                    "name": name,
                    "source": to_posix(entry_source),
                    "target": to_posix(target),
                }
            )

        if not dry_run and merged_entries:
            save_harnesses_config(resolved_cfg, merged_entries)
        version_file = write_installed_version(home=home, dry_run=dry_run)

        return {
            "dry_run": dry_run,
            "refresh_only": True,
            "version": __version__,
            "version_file": to_posix(version_file),
            "config_path": to_posix(resolved_cfg),
            "source": to_posix(resolved_source),
            "installed": installed,
            "removed_legacy": [],
        }

    selected_names = list(harness_names) if harness_names is not None else list(targets.keys())
    installed = []
    removed_legacy: list[str] = []
    new_entries_by_name: dict[str, dict[str, Any]] = {}

    for name in selected_names:
        target = targets[name]
        method = "dry_run" if dry_run else refresh_harness_link(resolved_source, target)

        installed.append(
            {
                "name": name,
                "source": to_posix(resolved_source),
                "target": to_posix(target),
                "method": method,
            }
        )
        new_entries_by_name[name] = {
            "name": name,
            "source": to_posix(resolved_source),
            "target": to_posix(target),
        }

        if remove_legacy_v1:
            skills_root = target.parent
            for legacy_name in LEGACY_V1_SKILLS:
                legacy_path = skills_root / legacy_name
                if legacy_path.exists() or legacy_path.is_symlink():
                    removed_legacy.append(to_posix(legacy_path))
                    if not dry_run:
                        _remove_path(legacy_path)

    merged_entries = []
    seen_names: set[str] = set()
    for entry in existing_entries:
        ename = str(entry.get("name", ""))
        if ename in new_entries_by_name:
            merged_entries.append(new_entries_by_name[ename])
            seen_names.add(ename)
        else:
            merged_entries.append(entry)
            if ename:
                seen_names.add(ename)
    for name in selected_names:
        if name not in seen_names:
            merged_entries.append(new_entries_by_name[name])

    if not dry_run:
        save_harnesses_config(resolved_cfg, merged_entries)
    version_file = write_installed_version(home=home, dry_run=dry_run)

    return {
        "dry_run": dry_run,
        "refresh_only": False,
        "version": __version__,
        "version_file": to_posix(version_file),
        "config_path": to_posix(resolved_cfg),
        "source": to_posix(resolved_source),
        "installed": installed,
        "removed_legacy": removed_legacy,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for 'python -m ipd.harnesses'."""
    raw_args = list(sys.argv[1:] if argv is None else argv)
    as_json_hint = "--json" in raw_args

    parser = argparse.ArgumentParser(
        prog="python -m ipd.harnesses",
        description="Install thin ipd skill links and register ~/.ipd/harnesses.json",
    )
    parser.add_argument(
        "--source",
        default=None,
        help="Path to thin ipd skill directory (defaults to bundled skill -> ~/.ipd/skills/ipd)",
    )
    parser.add_argument(
        "--harnesses",
        default=None,
        help="Comma-separated harness subset (copilot,claude,antigravity)",
    )
    parser.add_argument("--home", default=None, help="Override home directory")
    parser.add_argument("--refresh-only", action="store_true", help="Refresh existing entries in ~/.ipd/harnesses.json")
    parser.add_argument("--keep-legacy", action="store_true", help="Do not remove legacy v1 skill directories")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without mutating disk")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON envelope on stdout")

    ns = parser.parse_args(raw_args)
    harness_list = (
        [h.strip() for h in ns.harnesses.split(",") if h.strip()]
        if ns.harnesses is not None
        else None
    )
    home_path = Path(ns.home).expanduser().resolve() if ns.home else None
    source_path = Path(ns.source) if ns.source else None

    try:
        data = register_and_install_harnesses(
            source_path,
            harness_names=harness_list,
            home=home_path,
            remove_legacy_v1=not ns.keep_legacy,
            refresh_only=ns.refresh_only,
            dry_run=ns.dry_run,
        )
    except IpdError as exc:
        emit_output(error_envelope("harnesses", exc.code, exc.message), as_json=as_json_hint)
        return exc.exit_code
    except OSError as exc:
        emit_output(error_envelope("harnesses", "FS_ERROR", str(exc)), as_json=as_json_hint)
        return EXIT_IO

    emit_output(success_envelope("harnesses", data), as_json=ns.as_json)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
