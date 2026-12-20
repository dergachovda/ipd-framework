"""Command-line entrypoint for the standalone ipd CLI."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from ipd import __version__
from ipd.commands.init_cmd import run_init
from ipd.commands.status_cmd import run_status
from ipd.envelope import emit_output, error_envelope, success_envelope
from ipd.errors import EXIT_CONFLICT, EXIT_IO, EXIT_OK, IpdError


class IpdArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that raises structured IpdError instead of calling sys.exit."""

    def error(self, message: str) -> None:  # type: ignore[override]
        raise IpdError("INVALID_ARGS", message, EXIT_CONFLICT)


def _build_parser() -> IpdArgumentParser:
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
    parser.add_argument("--version", action="version", version=f"ipd {__version__}")

    subparsers = parser.add_subparsers(dest="command")

    p_init = subparsers.add_parser("init", parents=[global_flags], help="Initialize .ipd/ in a repository")
    p_init.add_argument("--adr-dir", default="docs/adr", help="ADR directory relative to repo root")
    p_init.add_argument("--with-spec", action="store_true", help="Create SPEC.md stub if missing")
    p_init.add_argument("--local", action="store_true", help="Exclude .ipd/ via .git/info/exclude")
    p_init.add_argument("--no-git", action="store_true", help="Skip Git ignore/exclude updates")

    subparsers.add_parser("status", parents=[global_flags], help="Show tracker status and stale locks")

    for name, help_text in (
        ("next-id", "Atomically claim the next ID and create an idea stub"),
        ("plan", "Create a plan for an existing work item"),
        ("split", "Decompose an oversized item into flat NNNN child items"),
        ("set-status", "Transition work-item status"),
        ("close", "Write final ADR and mark work item implemented"),
        ("sync", "Regenerate index.json and log.md from YAML frontmatter"),
        ("search", "Search work items and ADRs"),
        ("update", "Check/apply CLI updates and refresh harness links"),
    ):
        subparsers.add_parser(name, parents=[global_flags], help=help_text)

    return parser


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

    parser = _build_parser()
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
                with_spec=ns.with_spec,
                local=ns.local,
                no_git=ns.no_git,
                dry_run=dry_run,
            )
        elif command == "status":
            data = run_status(repo)
        else:
            raise IpdError(
                "NOT_IMPLEMENTED",
                f"Command '{command}' is not implemented yet",
                EXIT_CONFLICT,
            )
    except IpdError as exc:
        emit_output(error_envelope(command, exc.code, exc.message), as_json=as_json)
        return exc.exit_code
    except OSError as exc:
        emit_output(error_envelope(command, "FS_ERROR", str(exc)), as_json=as_json)
        return EXIT_IO

    emit_output(success_envelope(command, data), as_json=as_json)
    return EXIT_OK
