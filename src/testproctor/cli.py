"""Command-line interface for testproctor."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from testproctor import __version__
from testproctor.check import CollectError, run_check
from testproctor.report.text import exit_code, format_text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="testproctor",
        description="Catch your coding agent cheating on tests.",
    )
    parser.add_argument("--version", action="store_true", help="print version and exit")
    sub = parser.add_subparsers(dest="command")

    check_p = sub.add_parser("check", help="analyze the current git diff for test cheats")
    check_p.add_argument(
        "--base",
        metavar="REF",
        help="compare against this git ref (default: HEAD / staged heuristic)",
    )
    check_p.add_argument(
        "--staged",
        action="store_true",
        help="only analyze staged changes",
    )
    check_p.add_argument(
        "--format",
        choices=("text",),
        default="text",
        dest="fmt",
        help="output format (default: text)",
    )
    check_p.add_argument(
        "--cwd",
        type=Path,
        default=None,
        help="repository root (default: current directory)",
    )

    args = parser.parse_args(argv)

    if args.version:
        print(f"testproctor {__version__}")
        return 0

    if args.command is None:
        parser.print_help()
        print(
            f"\ntestproctor {__version__}: use `testproctor check` to analyze a diff."
        )
        return 0

    if args.command == "check":
        return _cmd_check(args)

    parser.print_help()
    return 2


def _cmd_check(args: argparse.Namespace) -> int:
    try:
        result = run_check(cwd=args.cwd, base=args.base, staged=args.staged)
    except CollectError as exc:
        print(f"testproctor: {exc}", file=sys.stderr)
        return 2

    print(format_text(result))
    return exit_code(result)


if __name__ == "__main__":
    sys.exit(main())
