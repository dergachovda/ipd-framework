"""Command-line entrypoint for the standalone ipd CLI."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from ipd import __version__
from ipd.commands.close_cmd import run_close
from ipd.commands.doctor_cmd import run_doctor
from ipd.commands.init_cmd import run_init
from ipd.commands.migrate_cmd import run_migrate
from ipd.commands.next_id_cmd import run_next_id
from ipd.commands.plan_cmd import run_plan
from ipd.commands.search_cmd import run_search
from ipd.commands.set_status_cmd import run_set_status
from ipd.commands.split_cmd import run_split
from ipd.commands.status_cmd import run_status
from ipd.commands.sync_cmd import run_sync
from ipd.commands.update_cmd import run_update
from ipd.commands.version_cmd import run_version
from ipd.envelope import emit_output, error_envelope, success_envelope
from ipd.errors import EXIT_CONFLICT, EXIT_IO, EXIT_OK, IpdError
from ipd.harnesses import register_and_install_harnesses


class IpdArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that raises structured IpdError instead of calling sys.exit."""

    def error(self, message: str) -> None:  # type: ignore[override]
        raise IpdError("INVALID_ARGS", message, EXIT_CONFLICT)


def _build_parser() -> tuple[IpdArgumentParser, dict[str, argparse.ArgumentParser]]:
    global_flags = argparse.ArgumentParser(add_help=False)
    global_flags.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Emit a single JSON object on stdout",
    )
    global_flags.add_argument(
        "--repo",
        default=argparse.SUPPRESS,
        help="Target repository root (defaults to current working directory)",
    )
    global_flags.add_argument(
        "--dry-run",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Compute intended changes without mutating disk state",
    )

    parser = IpdArgumentParser(
        prog="ipd",
        description="Standalone IPD (Ideas -> Plans -> Decisions) CLI engine",
        parents=[global_flags],
    )
    parser.set_defaults(as_json=False, repo=None, dry_run=False)
    parser.add_argument("-v", "--version", action="version", version=f"ipd {__version__}")

    subparsers = parser.add_subparsers(dest="command")
    subparser_map: dict[str, argparse.ArgumentParser] = {}

    p_init = subparsers.add_parser("init", parents=[global_flags], help="Initialize .ipd/ in a repository")
    subparser_map["init"] = p_init
    p_init.add_argument("--adr-dir", default="docs/adr", help="ADR directory relative to repo root")
    p_init_mode = p_init.add_mutually_exclusive_group()
    p_init_mode.add_argument("--local", action="store_true", help="Exclude .ipd/ via .git/info/exclude (default)")
    p_init_mode.add_argument("--committed", action="store_true", help="Track .ipd/ in Git (ignore only .ipd/nextid.lock)")
    p_init.add_argument("--no-git", action="store_true", help="Skip Git ignore/exclude updates")
    p_init.add_argument("--agents", action="store_true", help="Create AGENTS.md stub if missing")
    p_init.add_argument("--spec", "--with-spec", dest="spec", action="store_true", help="Create SPEC.md stub if missing")
    p_init.add_argument("--readme", action="store_true", help="Create README.md stub if missing")
    p_init.add_argument("--docs", action="store_true", help="Create docs/ directory if missing")
    p_init.add_argument("--adr", action="store_true", help="Create ADR directory and index.md if missing")

    subparser_map["doctor"] = subparsers.add_parser("doctor", parents=[global_flags], help="Run read-only repository health diagnostics")

    p_version = subparsers.add_parser("version", parents=[global_flags], help="Show CLI version and optionally check for updates")
    subparser_map["version"] = p_version
    p_version.add_argument("--check", action="store_true", help="Query GitHub Releases for newer version")
    p_version.add_argument("--pre", action="store_true", help="Include pre-release versions when checking")

    p_help = subparsers.add_parser("help", parents=[global_flags], help="Show CLI or subcommand help")
    subparser_map["help"] = p_help
    p_help.add_argument("topic", nargs="?", default=None, help="Optional subcommand name")

    subparser_map["status"] = subparsers.add_parser("status", parents=[global_flags], help="Show tracker status and stale locks")

    p_next = subparsers.add_parser("next-id", parents=[global_flags], help="Atomically claim the next ID and create an idea stub")
    subparser_map["next-id"] = p_next
    p_next.add_argument("slug", help="Kebab-case slug for the work item")
    p_next.add_argument("--title", required=True, help="Human-readable title")
    p_next.add_argument("--tag", action="append", default=[], help="Tag (repeatable)")

    p_plan = subparsers.add_parser("plan", parents=[global_flags], help="Create a plan for an existing work item")
    subparser_map["plan"] = p_plan
    p_plan.add_argument("id", help="4-digit IPD ID")
    p_plan.add_argument("--start", action="store_true", help="Set status directly to in_progress")

    p_split = subparsers.add_parser("split", parents=[global_flags], help="Decompose an oversized item into flat NNNN child items")
    subparser_map["split"] = p_split
    p_split.add_argument("id", help="4-digit parent IPD ID")
    p_split.add_argument("--child", action="append", default=[], help="Child spec as '<slug>:<title>' (repeatable)")
    p_split.add_argument("--kind", default="idea", choices=("idea", "plan"), help="Artifact kind to scaffold for children")
    p_split.add_argument("--from-json", dest="from_json", default=None, help="JSON file path or '-' for stdin")

    p_set = subparsers.add_parser("set-status", parents=[global_flags], help="Transition work-item status")
    subparser_map["set-status"] = p_set
    p_set.add_argument("id", help="4-digit IPD ID")
    p_set.add_argument("status", help="Target status")
    p_set.add_argument("--reason", default=None, help="Optional reason for dropped/rejected/wont_fix")

    p_close = subparsers.add_parser("close", parents=[global_flags], help="Write final ADR and mark work item implemented")
    subparser_map["close"] = p_close
    p_close.add_argument("id", help="4-digit IPD ID")
    p_close.add_argument("--title", required=True, help="ADR title")
    p_close.add_argument("--spec-impact", default="none", choices=("none", "minor", "breaking"), help="Impact on SPEC.md")
    p_close.add_argument("--supersedes", default=None, help="4-digit ID of superseded ADR")
    p_close.add_argument("--tag", action="append", default=[], help="Tag (repeatable)")
    p_close.add_argument("--force", action="store_true", help="Override open-children umbrella guardrail")

    p_sync = subparsers.add_parser("sync", parents=[global_flags], help="Regenerate index.json and log.md from YAML frontmatter")
    subparser_map["sync"] = p_sync
    p_sync.add_argument("--check", action="store_true", help="Check for drift without modifying files")

    subparser_map["migrate"] = subparsers.add_parser(
        "migrate",
        parents=[global_flags],
        help="Upgrade legacy .ipd/ (ideas/, plans/) to stage-ordered subfolders",
    )

    p_search = subparsers.add_parser("search", parents=[global_flags], help="Search work items and ADRs")
    subparser_map["search"] = p_search
    p_search.add_argument("--query", default=None, help="Case-insensitive text filter")
    p_search.add_argument("--status", default=None, help="Filter by status")
    p_search.add_argument("--tag", default=None, help="Filter by tag")
    p_search.add_argument("--symptom", default=None, help="Filter ADRs by symptom")
    p_search.add_argument("--parent", default=None, help="Filter items by parent NNNN ID")
    p_search.add_argument("--include-raws", action="store_true", help="Include freeform files in .ipd/00_raws/")
    p_search.add_argument("--include-docs", action="store_true", help="Include freeform files in .ipd/40_docs/")
    p_search.add_argument("--all", dest="include_all", action="store_true", help="Include both 00_raws/ and 40_docs/")

    p_update = subparsers.add_parser("update", parents=[global_flags], help="Upgrade standalone ipd CLI and refresh harness links")
    subparser_map["update"] = p_update
    p_update.add_argument("--check", action="store_true", help="Check for newer release without applying")
    p_update.add_argument("--pre", action="store_true", help="Include pre-release versions (e.g. -rc1)")
    p_update.add_argument("--version", dest="target_version", default=None, help="Specific release tag")
    p_update.add_argument("--force", action="store_true", help="Reinstall target release even if current version is up to date")

    p_harnesses = subparsers.add_parser("harnesses", parents=[global_flags], help="Install or refresh bundled ipd skill for agent harnesses")
    subparser_map["harnesses"] = p_harnesses
    p_harnesses.add_argument("--harnesses", default=None, help="Comma-separated harness subset (copilot,claude,antigravity)")
    p_harnesses.add_argument("--home", default=None, help="Override home directory")
    p_harnesses.add_argument("--source", default=None, help="Override skill source directory (defaults to bundled skill)")
    p_harnesses.add_argument("--refresh-only", action="store_true", help="Refresh existing entries in ~/.ipd/harnesses.json")
    p_harnesses.add_argument("--keep-legacy", action="store_true", help="Do not remove legacy v1 skill directories")

    return parser, subparser_map


def _detect_command_hint(argv: Sequence[str]) -> str:
    for token in argv:
        if not token.startswith("-"):
            return token
    return "ipd"


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning SPEC.md exit codes (0, 2, 3, 4)."""
    raw_args = list(sys.argv[1:] if argv is None else argv)
    as_json_hint = "--json" in raw_args
    cmd_hint = _detect_command_hint(raw_args)

    parser, subparser_map = _build_parser()
    try:
        ns = parser.parse_args(raw_args)
    except IpdError as exc:
        emit_output(error_envelope(cmd_hint, exc.code, exc.message), as_json=as_json_hint)
        return exc.exit_code

    as_json: bool = bool(ns.as_json)
    command: str | None = ns.command
    if not command:
        emit_output(
            error_envelope("ipd", "INVALID_ARGS", "Missing subcommand; run 'ipd --help'"),
            as_json=as_json,
        )
        return EXIT_CONFLICT

    repo = Path(ns.repo).resolve() if ns.repo else Path.cwd().resolve()
    dry_run: bool = bool(ns.dry_run)

    try:
        if command == "init":
            data = run_init(
                repo,
                adr_dir=ns.adr_dir,
                committed=ns.committed,
                local=ns.local,
                no_git=ns.no_git,
                agents=ns.agents,
                spec=ns.spec,
                readme=ns.readme,
                docs=ns.docs,
                adr=ns.adr,
                dry_run=dry_run,
            )
        elif command == "doctor":
            data = run_doctor(repo)
        elif command == "version":
            data = run_version(check=ns.check, pre=ns.pre)
        elif command == "help":
            if ns.topic is None:
                help_text = parser.format_help()
            elif ns.topic in subparser_map:
                help_text = subparser_map[ns.topic].format_help()
            else:
                raise IpdError("INVALID_ARGS", f"Unknown command '{ns.topic}'", EXIT_CONFLICT)
            if not as_json:
                sys.stdout.write(help_text)
                return EXIT_OK
            data = {"command": ns.topic or "ipd", "help": help_text}
        elif command == "status":
            data = run_status(repo)
        elif command == "next-id":
            data = run_next_id(repo, slug=ns.slug, title=ns.title, tags=ns.tag, dry_run=dry_run)
        elif command == "plan":
            data = run_plan(repo, item_id=ns.id, start=ns.start, dry_run=dry_run)
        elif command == "split":
            data = run_split(
                repo,
                parent_id=ns.id,
                child_specs=ns.child,
                kind=ns.kind,
                from_json=ns.from_json,
                dry_run=dry_run,
            )
        elif command == "set-status":
            data = run_set_status(repo, item_id=ns.id, status=ns.status, reason=ns.reason, dry_run=dry_run)
        elif command == "close":
            data = run_close(
                repo,
                item_id=ns.id,
                title=ns.title,
                spec_impact=ns.spec_impact,
                supersedes=ns.supersedes,
                tags=ns.tag,
                force=ns.force,
                dry_run=dry_run,
            )
        elif command == "sync":
            data = run_sync(repo, check=ns.check, dry_run=dry_run)
        elif command == "migrate":
            data = run_migrate(repo, dry_run=dry_run)
        elif command == "search":
            data = run_search(
                repo,
                query=ns.query,
                status=ns.status,
                tag=ns.tag,
                symptom=ns.symptom,
                parent=ns.parent,
                include_raws=ns.include_raws,
                include_docs=ns.include_docs,
                include_all=ns.include_all,
            )
        elif command == "update":
            data = run_update(
                repo,
                check=ns.check,
                pre=ns.pre,
                version=ns.target_version,
                force=ns.force,
                dry_run=dry_run,
            )
        elif command == "harnesses":
            harness_list = (
                [h.strip() for h in ns.harnesses.split(",") if h.strip()]
                if ns.harnesses is not None
                else None
            )
            home_path = Path(ns.home).expanduser().resolve() if ns.home else None
            source_path = Path(ns.source) if ns.source else None
            data = register_and_install_harnesses(
                source_path,
                harness_names=harness_list,
                home=home_path,
                remove_legacy_v1=not ns.keep_legacy,
                refresh_only=ns.refresh_only,
                dry_run=dry_run,
            )
        else:
            raise IpdError("INVALID_ARGS", f"Unknown command '{command}'", EXIT_CONFLICT)
    except IpdError as exc:
        emit_output(error_envelope(command, exc.code, exc.message), as_json=as_json)
        return exc.exit_code
    except OSError as exc:
        emit_output(error_envelope(command, "FS_ERROR", str(exc)), as_json=as_json)
        return EXIT_IO

    emit_output(success_envelope(command, data), as_json=as_json)
    return EXIT_OK
