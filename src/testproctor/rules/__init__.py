"""Rule registry and runner."""

from __future__ import annotations

from pathlib import Path

from testproctor.collect import is_config_file, is_javascript_test_file, is_pytest_file
from testproctor.model import DiffPair, Finding, RuleContext, TestFile
from testproctor.parsers.javascript import parse_javascript_tests
from testproctor.parsers.python import parse_python_tests
from testproctor.rules.base import Rule
from testproctor.rules.tt001 import TT001
from testproctor.rules.tt002 import TT002
from testproctor.rules.tt003 import TT003
from testproctor.rules.tt004 import TT004
from testproctor.rules.tt005 import TT005
from testproctor.rules.tt006 import TT006
from testproctor.rules.tt007 import TT007
from testproctor.rules.tt008 import TT008
from testproctor.rules.tt009 import TT009
from testproctor.rules.tt011 import TT011

DEFAULT_RULES: tuple[Rule, ...] = (
    TT001(),
    TT002(),
    TT003(),
    TT004(),
    TT005(),
    TT006(),
    TT007(),
    TT008(),
    TT009(),
    TT011(),
)


def parse_pair(pair: DiffPair) -> tuple[TestFile, TestFile]:
    """Parse the before/after sides of a DiffPair."""
    return _to_test_file(pair.path, pair.before), _to_test_file(pair.path, pair.after)


def run_rules(
    pair: DiffPair,
    *,
    rules: tuple[Rule, ...] | None = None,
    ctx: RuleContext | None = None,
    parsed: tuple[TestFile, TestFile] | None = None,
) -> list[Finding]:
    """Parse before/after and run all rules on a DiffPair."""
    context = ctx or RuleContext()
    before, after = parsed if parsed is not None else parse_pair(pair)
    active = rules if rules is not None else DEFAULT_RULES
    findings: list[Finding] = []
    for rule in active:
        if isinstance(rule, TT009) and not is_config_file(pair.path):
            continue
        findings.extend(rule.check(before, after, context))
    return findings


def _to_test_file(path: str, source: str | None) -> TestFile:
    if source is None:
        return TestFile(path=path, tests=(), source="")
    if is_config_file(path) and not path.endswith((".py",)):
        # Keep raw source for TT009 (toml/yaml/json/js configs)
        if not is_javascript_test_file(path):
            return TestFile(path=path, tests=(), source=source)
    if is_javascript_test_file(path) or _looks_like_js(path):
        return parse_javascript_tests(path, source)
    if is_pytest_file(path) or path.endswith(".py"):
        return parse_python_tests(path, source)
    # Fallback: try by extension
    if _looks_like_js(path):
        return parse_javascript_tests(path, source)
    return parse_python_tests(path, source)


def _looks_like_js(path: str) -> bool:
    return Path(path).suffix.lower() in {
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".mts",
        ".cts",
    }


__all__ = [
    "DEFAULT_RULES",
    "TT001",
    "TT002",
    "TT003",
    "TT004",
    "TT005",
    "TT006",
    "TT007",
    "TT008",
    "TT009",
    "TT011",
    "parse_pair",
    "run_rules",
]
