"""Command-line interface for testproctor."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from testproctor import __version__
from testproctor.check import CollectError, repo_root, run_check
from testproctor.config import FAIL_ON, ConfigError, load_config
from testproctor.corpus import format_corpus_report, run_corpus
from testproctor.integrations.claude import init_claude, run_claude_hook
from testproctor.integrations.cursor import init_cursor
from testproctor.integrations.precommit import InitError, init_precommit
from testproctor.report import exit_code, format_report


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
        choices=("text", "json", "sarif"),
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
    check_p.add_argument(
        "--fail-on",
        choices=FAIL_ON,
        default=None,
        help="exit 1 when findings reach this level (default: error, or fail_on in config)",
    )
    check_p.add_argument(
        "--disable",
        metavar="RULES",
        default="",
        help="comma-separated rule ids to skip, e.g. TT004,TT007",
    )

    init_p = sub.add_parser(
        "init",
        help="install integrations (pre-commit, Claude Code, Cursor)",
    )
    init_p.add_argument(
        "--cwd",
        type=Path,
        default=None,
        help="repository root (default: current directory)",
    )
    init_p.add_argument(
        "--force",
        action="store_true",
        help="replace existing managed integration files",
    )
    init_p.add_argument(
        "--pre-commit",
        action="store_true",
        help="install git pre-commit hook only",
    )
    init_p.add_argument(
        "--claude",
        action="store_true",
        help="install Claude Code hooks only",
    )
    init_p.add_argument(
        "--cursor",
        action="store_true",
        help="install Cursor rule only",
    )

    hook_p = sub.add_parser(
        "hook",
        help="agent hook entrypoints (usually called by Claude Code, not by hand)",
    )
    hook_sub = hook_p.add_subparsers(dest="hook_target")
    claude_hook = hook_sub.add_parser("claude", help="Claude Code PostToolUse/Stop handler")
    claude_hook.add_argument(
        "--event",
        default=None,
        help="override hook event name (e.g. stop, PostToolUse)",
    )
    claude_hook.add_argument(
        "--cwd",
        type=Path,
        default=None,
        help="repository root (default: CLAUDE_PROJECT_DIR or cwd)",
    )

    corpus_p = sub.add_parser(
        "corpus",
        help="run the corpus benchmark (precision, recall, false positives)",
    )
    corpus_p.add_argument(
        "--path",
        type=Path,
        default=None,
        help="corpus cases directory (default: packaged / repo corpus/cases)",
    )
    corpus_p.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="list every case, not only failures",
    )

    args = parser.parse_args(argv)

    if args.version:
        print(f"testproctor {__version__}")
        return 0

    if args.command is None:
        parser.print_help()
        print(
            f"\ntestproctor {__version__}: try `check`, `init`, or `corpus`."
        )
        return 0

    if args.command == "check":
        return _cmd_check(args)
    if args.command == "init":
        return _cmd_init(args)
    if args.command == "hook":
        return _cmd_hook(args)
    if args.command == "corpus":
        return _cmd_corpus(args)

    parser.print_help()
    return 2


def _cmd_check(args: argparse.Namespace) -> int:
    try:
        config = load_config(repo_root(args.cwd)).with_overrides(
            disable=[r for r in args.disable.split(",") if r.strip()],
            fail_on=args.fail_on,
        )
        result = run_check(cwd=args.cwd, base=args.base, staged=args.staged, config=config)
    except (CollectError, ConfigError) as exc:
        print(f"testproctor: {exc}", file=sys.stderr)
        return 2

    print(format_report(result, args.fmt))
    return exit_code(result)


def _cmd_init(args: argparse.Namespace) -> int:
    selected = args.pre_commit or args.claude or args.cursor
    do_pre = args.pre_commit or not selected
    do_claude = args.claude or not selected
    do_cursor = args.cursor or not selected

    try:
        if do_pre:
            hook = init_precommit(args.cwd, force=args.force)
            print(f"Installed pre-commit hook: {hook}")
        if do_claude:
            settings = init_claude(args.cwd, force=args.force)
            print(f"Installed Claude Code hooks: {settings}")
        if do_cursor:
            rule = init_cursor(args.cwd, force=args.force)
            print(f"Installed Cursor rule: {rule}")
    except InitError as exc:
        print(f"testproctor: {exc}", file=sys.stderr)
        return 2

    print("Done. Agents/hooks will surface TT0xx findings so they can be fixed.")
    return 0


def _cmd_hook(args: argparse.Namespace) -> int:
    if args.hook_target != "claude":
        print("testproctor: use `testproctor hook claude`", file=sys.stderr)
        return 2
    return run_claude_hook(event=args.event, cwd=args.cwd)


def _cmd_corpus(args: argparse.Namespace) -> int:
    results = run_corpus(args.path)
    print(format_corpus_report(results, verbose=args.verbose))
    if not results:
        return 2
    return 0 if all(r.acceptable for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())

